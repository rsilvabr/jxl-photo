"""Round 114 of the cross-review fixes (U-02, U-03, U-06, U-07).

A damaged JPEG or PNG is never converted to a pixel JXL and called OK; the JXL
of a JPEG/PNG is decoded and compared with it before the source is deleted;
a 16-bit PNG exported from a JXL is proven (its CRCs and image data, its pixel
record, its pixels against the JXL) before the JXL is deleted.

Real cjxl, djxl, exiftool and ImageMagick; every path that a run touches is
inside a folder with Japanese, brackets, a space and '%'. The owner's real
fixtures (JXLPHOTO_FIXTURES, default E:\\TESTE) are used when present.

Pre-fix proof: copy this file and conftest.py next to the scripts of the
commit before (git show 9e0fa73:<file>) and run it there.
"""
import os
import shutil
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import jxl_jpeg_transcoder as tr  # noqa: E402
import jxl_photo_common as common  # noqa: E402

_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason="needs cjxl, djxl and exiftool on PATH")
needs_magick = pytest.mark.skipif(not shutil.which("magick"), reason="needs ImageMagick")

# Japanese (matsudayama), brackets, a space and '%' (AGENTS.md, Verification).
HOSTILE = "\u677e\u7530\u5c71 [FINAL] 100%off %d"
FIXTURES = Path(os.environ.get("JXLPHOTO_FIXTURES") or r"E:\TESTE")


# ----------------------------------------------------------------- PNG makers

def _chunk(kind: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


_SIG = b"\x89PNG\r\n\x1a\n"
_CH = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
_ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
          (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))


def _rows(arr, depth, ctype):
    """Raw scanlines (filter 0) of a 2D/3D array of samples."""
    h, w = arr.shape[:2]
    ch = _CH[ctype]
    flat = arr.reshape(h, w * ch)
    out = []
    for r in range(h):
        if depth == 16:
            line = flat[r].astype(">u2").tobytes()
        elif depth == 8:
            line = flat[r].astype(np.uint8).tobytes()
        else:
            bits = "".join(format(int(v), f"0{depth}b") for v in flat[r])
            bits += "0" * (-len(bits) % 8)
            line = int(bits, 2).to_bytes(len(bits) // 8, "big") if bits else b""
        out.append(b"\x00" + line)
    return b"".join(out)


def _png(arr, depth=8, ctype=2, interlace=False, idat_size=None, plte=None, extra=b""):
    """A PNG written by hand (any depth, colour type, Adam7), IDAT split in
    pieces of idat_size bytes."""
    h, w = arr.shape[:2]
    if interlace:
        raw = b""
        for x0, y0, dx, dy in _ADAM7:
            sub = arr[y0::dy, x0::dx]
            if sub.shape[0] and sub.shape[1]:
                raw += _rows(sub, depth, ctype)
    else:
        raw = _rows(arr, depth, ctype)
    comp = zlib.compress(raw, 6)
    size = idat_size or len(comp) or 1
    idats = b"".join(_chunk(b"IDAT", comp[i:i + size]) for i in range(0, len(comp), size))
    out = _SIG + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, ctype, 0, 0,
                                             1 if interlace else 0))
    if plte is not None:
        out += _chunk(b"PLTE", plte)
    return out + extra + idats + _chunk(b"IEND", b"")


def _noise(h, w, ch, dtype=np.uint8, seed=1):
    rng = np.random.default_rng(seed)
    top = 65535 if dtype == np.uint16 else 255
    y, x = np.mgrid[0:h, 0:w]
    base = ((x * 7 + y * 3) % (top + 1)).astype(np.int64)
    a = np.stack([(base + 40 * c) % (top + 1) for c in range(ch)], -1)
    a = (a + rng.integers(0, top // 20 + 1, a.shape)) % (top + 1)
    return a.astype(dtype)


def _sound_pngs():
    """(name, bytes) of sound PNGs of every kind the check must accept."""
    import imagecodecs
    out = [
        ("rgb8", imagecodecs.png_encode(_noise(40, 50, 3))),
        ("rgb16", imagecodecs.png_encode(_noise(40, 50, 3, np.uint16))),
        ("rgba8", imagecodecs.png_encode(_noise(33, 21, 4))),
        ("rgba16", imagecodecs.png_encode(_noise(33, 21, 4, np.uint16))),
        ("gray8", imagecodecs.png_encode(_noise(17, 19, 1)[..., 0])),
        ("gray16", imagecodecs.png_encode(_noise(17, 19, 1, np.uint16)[..., 0])),
        ("gray_alpha8", _png(_noise(9, 13, 2), 8, 4)),
        ("gray_alpha16", _png(_noise(9, 13, 2, np.uint16), 16, 4)),
        ("palette8", _png(_noise(12, 15, 1) % 4, 8, 3, plte=bytes(range(12)))),
        ("palette2", _png(_noise(12, 15, 1) % 4, 2, 3, plte=bytes(range(12)))),
        ("gray1", _png(_noise(11, 17, 1) % 2, 1, 0)),
        ("gray4", _png(_noise(11, 17, 1) % 16, 4, 0)),
        ("many_idats", _png(_noise(64, 64, 3), 8, 2, idat_size=97)),
        ("trailing_after_iend", imagecodecs.png_encode(_noise(8, 8, 3)) + b"APPENDED DATA"),
        ("ancillary_before_idat", _png(_noise(8, 8, 3), extra=_chunk(b"tEXt", b"k\x00v"))),
    ]
    for (h, w) in ((1, 1), (3, 5), (8, 8), (9, 17), (37, 23)):
        for depth, ctype, ch in ((8, 2, 3), (16, 6, 4), (1, 0, 1), (8, 3, 1)):
            arr = _noise(h, w, ch, np.uint16 if depth == 16 else np.uint8)
            if depth < 8:
                arr = arr % (1 << depth)
            if ctype == 3:
                arr = arr % 3
            plte = bytes(range(9)) if ctype == 3 else None
            out.append((f"adam7_{h}x{w}_{depth}_{ctype}",
                        _png(arr, depth, ctype, interlace=True, plte=plte)))
    return out


SOUND = _sound_pngs()


@pytest.mark.parametrize("name,data", SOUND, ids=[n for n, _ in SOUND])
def test_sound_png_is_whole(tmp_path, name, data):
    import imagecodecs
    p = tmp_path / f"{name}.png"
    p.write_bytes(data)
    assert common._png_structure_problem(p) is None
    assert tr._verify_file_integrity(p) is True
    # The hand-made ones are real PNGs: libpng (imagecodecs) reads them.
    if not name.startswith("palette2") and not name.startswith("gray1") \
            and not name.startswith("gray4"):
        imagecodecs.png_decode(data)


def _idat_spans(data):
    spans, i = [], 8
    while i + 8 <= len(data):
        n, kind = struct.unpack(">I4s", data[i:i + 8])
        if kind == b"IDAT":
            spans.append((i, n))
        i += 12 + n
    return spans


def _base16():
    return _png(_noise(400, 600, 3, np.uint16), 16, 2, idat_size=65536)


def _damaged_pngs():
    d = _base16()
    spans = _idat_spans(d)
    assert len(spans) >= 4
    k = len(spans) // 2
    i, n = spans[k]
    out = {}
    b = bytearray(d)
    b[i + 8 + 100] ^= 0x10
    out["bitflip_crc_wrong"] = bytes(b)
    # the same bit flipped, and the chunk's CRC written again: the Adler-32
    # of the zlib stream (or the stream itself) breaks
    data = bytearray(d[i + 8:i + 8 + n])
    data[100] ^= 0x10
    out["bitflip_crc_fixed"] = d[:i] + _chunk(b"IDAT", bytes(data)) + d[i + 12 + n:]
    b = bytearray(d)
    b[i + 8:i + 8 + 4096] = b"\x00" * 4096
    out["4kb_zeroed"] = bytes(b)
    a, z = spans[1][0], spans[-1][0]
    out["middle_idats_gone"] = d[:a] + d[z:]
    out["cut60_tail_pasted"] = d[: int(len(d) * .6)] + d[-65536:]
    out["cut60"] = d[: int(len(d) * .6)]
    out["cut60_iend"] = d[: int(len(d) * .6)] + _chunk(b"IEND", b"")
    out["last_idat_gone"] = d[:spans[-1][0]] + _chunk(b"IEND", b"")
    out["ihdr_not_first"] = _SIG + _chunk(b"tEXt", b"k\x00v") + d[8:]
    sm = _png(_noise(64, 64, 3), 8, 2, idat_size=97)
    sp = _idat_spans(sm)
    j = sp[1][0]
    out["idats_split_by_a_chunk"] = sm[:j] + _chunk(b"tEXt", b"k\x00v") + sm[j:]
    out["palette_without_plte"] = _png(_noise(12, 15, 1) % 4, 8, 3)
    # the stream inflates to more than IHDR asks for
    h, w = 8, 8
    raw = _rows(_noise(h, w, 3), 8, 2) + b"\x00" * 50
    out["too_much_data"] = (_SIG + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                            + _chunk(b"IDAT", zlib.compress(raw)) + _chunk(b"IEND", b""))
    out["not_a_png"] = b"\xff\xd8\xff\xe0" + b"\x00" * 40
    out["empty"] = b""
    return out


DAMAGED = _damaged_pngs()


@pytest.mark.parametrize("name", sorted(DAMAGED))
def test_damaged_png_is_named(tmp_path, name):
    p = tmp_path / f"{name}.png"
    p.write_bytes(DAMAGED[name])
    why = common._png_structure_problem(p)
    assert isinstance(why, str) and why, name
    assert tr._verify_file_integrity(p) is False


def test_old_png_check_passed_these(tmp_path):
    """The four damages of the cross-review's gate_test.py, which the old
    check ("IEND in the last 64 KB") passed, are refused now."""
    for name in ("bitflip_crc_wrong", "4kb_zeroed", "middle_idats_gone", "cut60_tail_pasted"):
        p = tmp_path / f"{name}.png"
        p.write_bytes(DAMAGED[name])
        assert tr._verify_file_integrity(p) is False, name


def test_png_fuzz_never_raises(tmp_path):
    """Fail closed: whatever byte is changed, an answer, never an exception;
    and a change before IEND is never 'whole'."""
    import imagecodecs
    d = imagecodecs.png_encode(_noise(30, 40, 3))
    iend = d.rindex(b"IEND") - 4
    rng = np.random.default_rng(7)
    p = tmp_path / "f.png"
    for _ in range(300):
        b = bytearray(d)
        at = int(rng.integers(0, len(b)))
        b[at] ^= int(rng.integers(1, 256))
        p.write_bytes(bytes(b))
        why = common._png_structure_problem(p)
        if at < iend:
            assert isinstance(why, str), at


def test_png_unreadable_is_a_phrase(tmp_path):
    assert "could not be read" in common._png_structure_problem(tmp_path / "missing.png")


def _real_pngs():
    folder = FIXTURES / "PNG_varied"
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.suffix.lower() == ".png")


@pytest.mark.parametrize("path", _real_pngs(), ids=lambda p: p.name[:40])
def test_real_pngs_are_whole(path):
    with open(path, "rb") as f:
        is_png = f.read(8) == _SIG
    why = common._png_structure_problem(path)
    if is_png:
        assert why is None, why
    else:
        assert why == "not a PNG (no PNG signature)"


# ----------------------------------------------------------------- JPEGs

def _jpeg(path, arr=None, quality=90, **kw):
    from PIL import Image
    if arr is None:
        arr = _noise(600, 800, 3, seed=5)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr).save(path, "JPEG", quality=quality, **kw)
    return path


def _damaged_jpegs(src: bytes):
    """mk_damaged.py of the cross-review, on any JPEG."""
    n = len(src)
    sos = src.rfind(b"\xff\xda")
    mid = sos + (n - sos) // 2
    z = bytearray(src)
    z[mid: mid + max(4096, n // 10)] = b"\x00" * max(4096, n // 10)
    f = bytearray(src)
    f[mid] ^= 0x10
    return {
        "trunc60": src[: int(n * 0.6)],
        "trunc60_eoi": src[: int(n * 0.6)] + b"\xff\xd9",
        "zeroed_mid": bytes(z),
        "cut_mid": src[:mid] + src[mid + (n - mid) // 2:],
    }, bytes(f)


@needs_tools
def test_jpeg_damage_is_named(tmp_path):
    tr.setup_logger()
    good = _jpeg(tmp_path / HOSTILE / "ok.jpg")
    assert tr._jpeg_structure_problem(good) is None
    damaged, bitflip = _damaged_jpegs(good.read_bytes())
    for name, data in damaged.items():
        p = tmp_path / HOSTILE / f"{name}.jpg"
        p.write_bytes(data)
        why = tr._jpeg_structure_problem(p)
        assert isinstance(why, str) and "JPEG" in why, (name, why)
    # The documented limit: a JPEG has no checksum, and a bit flipped in its
    # scan that every decoder accepts cannot be found.
    p = tmp_path / HOSTILE / "bitflip.jpg"
    p.write_bytes(bitflip)
    assert tr._jpeg_structure_problem(p) is None


@needs_tools
@needs_magick
def test_zeroed_scan_needs_libjpeg(tmp_path, monkeypatch):
    """8 KB zeroed in the scan: cjxl's transcode keeps the bytes and says
    nothing; libjpeg (ImageMagick) says 'Corrupt JPEG data'. Without magick it
    is the documented limit."""
    tr.setup_logger()
    good = _jpeg(tmp_path / HOSTILE / "ok.jpg")
    damaged, _ = _damaged_jpegs(good.read_bytes())
    p = tmp_path / HOSTILE / "zeroed_mid.jpg"
    p.write_bytes(damaged["zeroed_mid"])
    why = tr._jpeg_structure_problem(p)
    assert why and "Corrupt JPEG data" in why, why
    monkeypatch.setattr(tr, "MAGICK_AVAILABLE", False)
    assert tr._jpeg_structure_problem(p) is None
    assert tr._jpeg_structure_problem(good) is None


@needs_tools
@pytest.mark.parametrize("kind", ["baseline420", "baseline444", "progressive", "gray",
                                  "restart", "icc", "exif_orientation6", "optimized"])
def test_sound_jpeg_kinds_pass(tmp_path, kind):
    from PIL import Image
    tr.setup_logger()
    p = tmp_path / HOSTILE / f"{kind}.jpg"
    arr = _noise(300, 400, 3, seed=3)
    if kind == "baseline420":
        _jpeg(p, arr, subsampling=2)
    elif kind == "baseline444":
        _jpeg(p, arr, subsampling=0)
    elif kind == "progressive":
        _jpeg(p, arr, progressive=True)
    elif kind == "gray":
        _jpeg(p, arr[..., 0])
    elif kind == "restart":
        _jpeg(p, arr, restart_marker_blocks=4)
    elif kind == "icc":
        from PIL import ImageCms
        icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        _jpeg(p, arr, icc_profile=icc)
    elif kind == "exif_orientation6":
        ex = Image.Exif()
        ex[0x0112] = 6
        _jpeg(p, arr, exif=ex.tobytes())
    else:
        _jpeg(p, arr, optimize=True)
    assert tr._jpeg_structure_problem(p) is None


@needs_tools
@needs_magick
def test_other_jpeg_kinds_go_to_magick(tmp_path, monkeypatch):
    """CMYK, arithmetic and 12-bit JPEGs: cjxl cannot rebuild them, so
    ImageMagick decodes them; a cut one is damage; without magick they
    cannot be checked (a phrase: fail closed)."""
    import imagecodecs
    from PIL import Image
    import subprocess
    tr.setup_logger()
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    arr = _noise(200, 300, 3, seed=9)
    Image.fromarray(arr).convert("CMYK").save(d / "cmyk.jpg", quality=90)
    _jpeg(tmp_path / "rgb.jpg", arr)
    # magick reads %d and %o in an OUTPUT name as patterns: write outside.
    subprocess.run(["magick", str(tmp_path / "rgb.jpg"), "-define",
                    "jpeg:arithmetic-coding=true", str(tmp_path / "arith.jpg")],
                   check=True, capture_output=True)
    shutil.move(str(tmp_path / "arith.jpg"), str(d / "arith.jpg"))
    (d / "j12.jpg").write_bytes(imagecodecs.jpeg8_encode(arr.astype(np.uint16) * 16,
                                                         level=90, bitspersample=12))
    assert common._jpeg_frame(d / "cmyk.jpg")[2] == 4
    assert common._jpeg_frame(d / "arith.jpg")[0] == 0xC9
    assert common._jpeg_frame(d / "j12.jpg")[1] == 12
    calls = []
    real = tr._run_captured
    monkeypatch.setattr(tr, "_run_captured",
                        lambda cmd, *a, **k: (calls.append(cmd[0]), real(cmd, *a, **k))[1])
    for name in ("cmyk", "arith", "j12"):
        p = d / f"{name}.jpg"
        assert tr._jpeg_structure_problem(p) is None, name
        data = p.read_bytes()
        cut = d / f"{name}_cut.jpg"
        sos = data.rfind(b"\xff\xda")
        mid = sos + (len(data) - sos) // 2
        cut.write_bytes(data[:mid] + b"\xff\xd9")
        why = tr._jpeg_structure_problem(cut)
        assert why and "does not decode cleanly" in why, (name, why)
    assert calls and set(calls) == {"magick"}
    monkeypatch.setattr(tr, "MAGICK_AVAILABLE", False)
    why = tr._jpeg_structure_problem(d / "cmyk.jpg")
    assert why and "cannot be checked" in why


@needs_tools
def test_the_check_writes_only_in_temp_dir(tmp_path, monkeypatch):
    tr.setup_logger()
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(tr, "TEMP_DIR", str(temp))
    src = _jpeg(tmp_path / HOSTILE / "a.jpg")
    before = sorted(p.name for p in src.parent.iterdir())
    seen = []
    real = tr._run_captured
    monkeypatch.setattr(tr, "_run_captured",
                        lambda cmd, *a, **k: (seen.append(list(cmd)), real(cmd, *a, **k))[1])
    assert tr._jpeg_structure_problem(src) is None
    (cmd,) = [c for c in seen if c[0] == "cjxl"]
    assert cmd[:2] == ["cjxl", str(src)] and "--lossless_jpeg=1" in cmd
    assert all(c[-1] == "null:" for c in seen if c[0] == "magick")
    assert Path(cmd[2]).resolve().is_relative_to(temp.resolve())
    assert list(temp.iterdir()) == []
    assert sorted(p.name for p in src.parent.iterdir()) == before


def test_a_check_that_cannot_run_is_a_phrase(tmp_path, monkeypatch):
    tr.setup_logger()
    p = tmp_path / "a.jpg"
    p.write_bytes(b"\xff\xd8\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00"
                  b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00\x00\xff\xd9")

    def boom(*a, **k):
        raise OSError("no cjxl")
    monkeypatch.setattr(tr, "_run_captured", boom)
    why = tr._jpeg_structure_problem(p)
    assert why and "could not be checked" in why


def _real_jpegs():
    folder = FIXTURES / "JPEG_varied"
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir()
                  if p.suffix.lower() in (".jpg", ".jpeg") and not p.name.startswith("_"))


@needs_tools
@pytest.mark.parametrize("path", _real_jpegs(), ids=lambda p: p.name[:40])
def test_real_jpegs_calibration(path):
    """The 70 real JPEGs: every sound one passes (MPO, Ultra HDR, progressive,
    restart markers, broken EXIF, CMYK-free); the damaged ones do not."""
    tr.setup_logger()
    why = tr._image_damage(path)
    if path.name.startswith("truncated_"):
        assert why, path.name
    else:
        # The empty file, the AppleDouble and the WebP are not JPEG/PNG by
        # content (the codec decides); the whole PNG named .jpg is checked as
        # the PNG it is.
        assert why is None, (path.name, why)


# --------------------------------------------------- end to end, encode side

def _run(tmp_path, *args):
    import subprocess
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"),
           "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
           "JXLPHOTO_NO_UPDATE_CHECK": "1", "APPDATA": str(tmp_path / "appdata")}
    r = subprocess.run([sys.executable, str(REPO / "jxl_jpeg_transcoder.py"), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600, env=env, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _e2e_folder(tmp_path):
    d = tmp_path / HOSTILE / "in"
    good = _jpeg(d / "ok (2).jpg")
    damaged, _ = _damaged_jpegs(good.read_bytes())
    for name, data in damaged.items():
        (d / f"{name}.jpg").write_bytes(data)
    (d / "png_ok.png").write_bytes(_base16())
    for name in ("bitflip_crc_wrong", "bitflip_crc_fixed", "middle_idats_gone",
                 "cut60_tail_pasted"):
        (d / f"png_{name}.png").write_bytes(DAMAGED[name])
    return d, sorted(damaged) , ["bitflip_crc_wrong", "bitflip_crc_fixed",
                                 "middle_idats_gone", "cut60_tail_pasted"]


@needs_tools
def test_force_convert_refuses_damaged_and_deletes_sound(tmp_path):
    """U-02/U-03 end to end. Before: 'Done: 10 OK', every source deleted."""
    d, jpegs, pngs = _e2e_folder(tmp_path)
    bytes_before = {p.name: p.read_bytes() for p in d.iterdir()}
    for attempt in (1, 2):              # run twice: the second sees its own outputs
        rc, out = _run(tmp_path, d, "--mode", "0", "--force-convert", "--distance", "1",
                       "--delete-source", "--delete-confirm-off", "--workers", "2",
                       *(("--delete-skipped",) if attempt == 2 else ()))
        assert rc == 1, out
        for name in jpegs:
            assert (d / f"{name}.jpg").read_bytes() == bytes_before[f"{name}.jpg"], out
            assert not (d / f"{name}.jxl").exists(), out
        for name in pngs:
            assert (d / f"png_{name}.png").read_bytes() == bytes_before[f"png_{name}.png"]
            assert not (d / f"png_{name}.jxl").exists(), out
        assert out.count("the image is damaged or cut short") >= len(jpegs) + len(pngs), out
        assert not (d / "ok (2).jpg").exists() and (d / "ok (2).jxl").exists(), out
        assert not (d / "png_ok.png").exists() and (d / "png_ok.jxl").exists(), out
        assert not list(d.glob("*.tmp")), list(d.iterdir())


@needs_tools
def test_lossless_route_is_unchanged(tmp_path):
    """--force-transcode is the JPEG's own bytes: no new check, no new call."""
    d = tmp_path / HOSTILE / "ll"
    good = _jpeg(d / "a.jpg")
    rc, out = _run(tmp_path, d, "--mode", "0", "--force-transcode")
    assert rc == 0, out
    assert (d / "a.jxl").exists() and good.exists()


@needs_tools
def test_codec_warning_with_exit_0_is_an_error(tmp_path, monkeypatch):
    """A damage warning cjxl prints with exit 0 (libpng's ADLER32) is the
    file's error even when the check before it saw nothing."""
    tr.setup_logger()
    src = tmp_path / HOSTILE / "a.png"
    src.parent.mkdir(parents=True)
    src.write_bytes(_base16())
    monkeypatch.setattr(tr, "_image_damage", lambda p: None, raising=False)
    real = tr._run_captured

    def fake(cmd, *a, **k):
        r = real(cmd, *a, **k)
        if cmd[0] == "cjxl":
            r.stderr = (r.stderr or b"") + b"libpng warning: IDAT: ADLER32 checksum mismatch\n"
        return r
    monkeypatch.setattr(tr, "_run_captured", fake)
    final = src.with_suffix(".jxl")
    res = tr.encode_to_jxl(src, final, final, effort=3, distance=1.0,
                           reconvert_val=True, smart=False)
    assert res[1] == "error" and "ADLER32" in res[2], res
    assert not final.exists() and src.exists()
    assert common._codec_damage_warning(b"iCCP: known incorrect sRGB profile") is None


# ------------------------------------------- the pixels in the delete gate (U-07)

def _recorded(tmp_path, monkeypatch, files, extra=()):
    """One real run with the lossy gate replaced by a recorder (the pattern of
    test_delete_gate_direct_transcoder.py)."""
    src = tmp_path / HOSTILE / "in"
    for name, maker in files.items():
        maker(src / name)
    seen = {}
    monkeypatch.setattr(tr, "_delete_converted_sources", lambda *a: seen.setdefault("args", a))
    monkeypatch.setattr(sys, "argv", ["jxl_jpeg_transcoder.py", str(src), "--mode", "0",
                                      "--workers", "1", "--force-convert", "--delete-source",
                                      "--delete-confirm-off", *extra])
    try:
        tr.main()
    except SystemExit:
        pass
    monkeypatch.undo()
    assert "args" in seen, "the gate was never reached: the test proves nothing"
    for key in tr._delete_stats:
        tr._delete_stats[key] = 0
    return src, seen["args"]


def _png_maker(arr, **kw):
    def make(path):
        import imagecodecs
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(imagecodecs.png_encode(arr) if not kw else _png(arr, **kw))
    return make


def _jpeg_maker(arr, **kw):
    def make(path):
        _jpeg(path, arr, **kw)
    return make


def _caught_at_encode(src, name, caplog, words):
    """Round 126 (#1022, #1023): a pixel encode is compared with its source in
    every run, before it takes its final name: a JXL that is not the picture
    is the file's ERROR, set aside as <name>_jxlphoto-error.jxl, its source
    kept, and nothing reaches the delete gate."""
    stem = Path(name).stem
    assert (src / name).exists(), caplog.text
    assert not (src / f"{stem}.jxl").exists(), caplog.text
    assert (src / f"{stem}_jxlphoto-error.jxl").exists(), caplog.text
    assert any(r.levelname == "ERROR" and "the pixel check failed" in r.getMessage()
               and words in r.getMessage() for r in caplog.records), caplog.text


def _gate(args):
    tr._delete_converted_sources(*args)
    return dict(tr._delete_stats)


@needs_tools
def test_sound_pixel_jxls_are_compared_and_deleted(tmp_path, monkeypatch, caplog):
    """No false KEEP: lossy JPEG (4:2:0, gray, progressive), PNG 8/16 bits,
    alpha, gray + alpha, palette, Adam7 -- all lossy (d=1)."""
    from PIL import Image
    a = _noise(120, 160, 3, seed=2)
    pal = _noise(30, 40, 1)[..., 0] % 3
    files = {
        "j420.jpg": _jpeg_maker(a, subsampling=2),
        "jgray.jpg": _jpeg_maker(a[..., 0]),
        "jprog.jpg": _jpeg_maker(a, progressive=True),
        "p8.png": _png_maker(a),
        "p16.png": _png_maker(_noise(60, 80, 3, np.uint16)),
        "rgba.png": _png_maker(np.dstack([a, np.where(a[..., 0] > 100, 255, 0).astype(np.uint8)])),
        "ga.png": _png_maker(_noise(40, 50, 2), depth=8, ctype=4),
        "pal.png": _png_maker(pal, depth=8, ctype=3, plte=bytes((0, 0, 0, 128, 20, 200, 255, 255, 0))),
        "adam7.png": _png_maker(a, depth=8, ctype=2, interlace=True),
    }
    # Round 124: the transcoder's lossy floor is 25 dB; noise at d=1 gives
    # 20-21 dB, so a sound JXL of these noise pictures is made at d=0.2.
    src, args = _recorded(tmp_path, monkeypatch, files, ("--distance", "0.2"))
    stats = _gate(args)
    assert stats["deleted"] == len(files), caplog.text
    assert not [p for p in src.iterdir() if p.suffix.lower() in (".jpg", ".png")]


@needs_tools
def test_sound_lossless_png_jxls_are_identical_and_deleted(tmp_path, monkeypatch, caplog):
    files = {
        "p16.png": _png_maker(_noise(60, 80, 3, np.uint16)),
        "rgba16.png": _png_maker(_noise(30, 20, 4, np.uint16)),
        "g8.png": _png_maker(_noise(30, 20, 1)[..., 0]),
        "pal.png": _png_maker(_noise(30, 40, 1)[..., 0] % 3, depth=8, ctype=3,
                              plte=bytes((0, 0, 0, 128, 20, 200, 255, 255, 0))),
    }
    src, args = _recorded(tmp_path, monkeypatch, files, ("--distance", "0"))
    stats = _gate(args)
    assert stats["deleted"] == len(files), caplog.text


@needs_tools
@pytest.mark.parametrize("orientation", [3, 6, 8])
def test_rotated_jpeg_is_compared_upright(tmp_path, monkeypatch, caplog, orientation):
    """djxl returns the picture upright; the source is turned the same way,
    once. Before the turn (the source as stored) it would not compare."""
    from PIL import Image
    ex = Image.Exif()
    ex[0x0112] = orientation
    a = _noise(90, 160, 3, seed=4)
    src, args = _recorded(tmp_path, monkeypatch,
                          {"rot.jpg": _jpeg_maker(a, exif=ex.tobytes())}, ("--distance", "1"))
    jxl = src / "rot.jxl"
    assert tr._jxl_orientation(jxl) == orientation
    assert tr._converted_pixels_keep_reason(src / "rot.jpg", jxl) is None
    monkeypatch.setattr(tr, "_orient_upright", lambda arr, o: arr)
    assert tr._converted_pixels_keep_reason(src / "rot.jpg", jxl) is not None
    monkeypatch.undo()
    stats = _gate(args)
    assert stats["deleted"] == 1, caplog.text


def _swap_source_in_cjxl(monkeypatch, other: Path):
    """cjxl encodes ANOTHER picture: the JXL of the run is not its source's."""
    real = tr._run_captured

    def fake(cmd, *a, **k):
        if cmd[0] == "cjxl" and "--lossless_jpeg=1" not in cmd:
            cmd = [cmd[0], str(other)] + list(cmd[2:])
        return real(cmd, *a, **k)
    monkeypatch.setattr(tr, "_run_captured", fake)


@needs_tools
def test_a_lossless_jxl_one_pixel_off_keeps_the_png(tmp_path, monkeypatch, caplog):
    """U-07: the JXL of a 16-bit PNG at d=0 with ONE pixel changed. Before,
    the gate read the boxes only and deleted the PNG."""
    import imagecodecs
    a = _noise(60, 80, 3, np.uint16)
    b = a.copy()
    b[30, 40, 1] ^= 0x0100
    other = tmp_path / "other.png"
    other.write_bytes(imagecodecs.png_encode(b))
    src = tmp_path / HOSTILE / "in"
    _png_maker(a)(src / "p16.png")
    _swap_source_in_cjxl(monkeypatch, other)
    seen = {}
    monkeypatch.setattr(tr, "_delete_converted_sources", lambda *x: seen.setdefault("args", x))
    monkeypatch.setattr(sys, "argv", ["jxl_jpeg_transcoder.py", str(src), "--mode", "0",
                                      "--workers", "1", "--force-convert", "--distance", "0",
                                      "--delete-source", "--delete-confirm-off"])
    try:
        tr.main()
    except SystemExit:
        pass
    monkeypatch.undo()
    for key in tr._delete_stats:
        tr._delete_stats[key] = 0
    stats = _gate(seen["args"])
    assert stats["deleted"] == 0, caplog.text
    _caught_at_encode(src, "p16.png", caplog, "the JXL is not this picture: a lossless JXL")


@needs_tools
def test_a_lossy_jxl_of_a_half_grey_picture_keeps_the_jpeg(tmp_path, monkeypatch, caplog):
    """The cross-review's case: the JXL holds the picture grey from the middle
    on (a cut JPEG read by the codec). Compared, it is not the picture."""
    from PIL import Image
    a = _noise(200, 300, 3, seed=8)
    grey = a.copy()
    grey[100:] = 128
    other = tmp_path / "grey.jpg"
    Image.fromarray(grey).save(other, quality=90)
    src = tmp_path / HOSTILE / "in"
    _jpeg(src / "photo.jpg", a)
    monkeypatch.setattr(tr, "_image_damage", lambda p: None, raising=False)
    _swap_source_in_cjxl(monkeypatch, other)
    seen = {}
    monkeypatch.setattr(tr, "_delete_converted_sources", lambda *x: seen.setdefault("args", x))
    monkeypatch.setattr(sys, "argv", ["jxl_jpeg_transcoder.py", str(src), "--mode", "0",
                                      "--workers", "1", "--force-convert", "--distance", "1",
                                      "--delete-source", "--delete-confirm-off"])
    try:
        tr.main()
    except SystemExit:
        pass
    monkeypatch.undo()
    for key in tr._delete_stats:
        tr._delete_stats[key] = 0
    stats = _gate(seen["args"])
    assert stats["deleted"] == 0, caplog.text
    # Round 124's check (N-2), then round 126: a JXL this run wrote that is
    # not the picture is the file's ERROR, caught before its final name.
    _caught_at_encode(src, "photo.jpg", caplog, "the JXL is not this picture:")


@needs_tools
def test_cannot_compare_keeps(tmp_path, monkeypatch):
    """No numpy/imagecodecs (D-14), a CMYK JPEG, an orientation that cannot be
    read: the source is kept, with the reason."""
    import builtins
    from PIL import Image
    tr.setup_logger()
    d = tmp_path / HOSTILE
    a = _noise(60, 80, 3, seed=6)
    jpg = _jpeg(d / "a.jpg", a)
    jxl = d / "a.jxl"
    import subprocess
    subprocess.run(["cjxl", str(jpg), str(jxl), "-d", "1", "--lossless_jpeg=0"],
                   check=True, capture_output=True)
    assert tr._converted_pixels_keep_reason(jpg, jxl) is None
    real_import = builtins.__import__

    def no_imagecodecs(name, *a, **k):
        if name == "imagecodecs":
            raise ImportError("No module named 'imagecodecs'")
        return real_import(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", no_imagecodecs)
    why = tr._converted_pixels_keep_reason(jpg, jxl)
    monkeypatch.undo()
    assert why and "numpy and imagecodecs are needed" in why
    # CMYK: cjxl cannot even encode it; its JPEG beside the RGB's JXL.
    cmyk = d / "c.jpg"
    Image.fromarray(a).convert("CMYK").save(cmyk, quality=90)
    why = tr._converted_pixels_keep_reason(cmyk, jxl)
    assert why and why.startswith("KEEP (the picture could not be compared") and "4 components" in why
    monkeypatch.setattr(tr, "_jxl_orientation", lambda p: None)
    why = tr._converted_pixels_keep_reason(jpg, jxl)
    assert why and "orientation could not be read" in why


@needs_tools
def test_lossy_icc_blob_says_why(tmp_path):
    """A JPEG whose profile cjxl keeps as an ICC blob: djxl returns linear
    sRGB. Round 116 (M-1 of this round's review): the decode is converted to
    the file's own profile and compared -- the JXL passes."""
    real = FIXTURES / "JPEG_varied" / "camera_rgb_profile__IMG_0556.jpg"
    if not real.exists():
        pytest.skip("owner's fixture not present")
    tr.setup_logger()
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    jpg = d / real.name
    shutil.copyfile(real, jpg)
    jxl = d / "a.jxl"
    import subprocess
    subprocess.run(["cjxl", str(jpg), str(jxl), "-d", "1", "--lossless_jpeg=0",
                    "--container=1"], check=True, capture_output=True)
    why = tr._converted_pixels_keep_reason(jpg, jxl)
    assert why is None


@needs_tools
def test_jbrd_output_is_left_to_the_reconstruction(tmp_path, monkeypatch, caplog):
    """A JPEG at d=0 is a jbrd archive: the pixel check does not run, the
    reconstruction gate decides, as before."""
    a = _noise(60, 80, 3)
    src, args = _recorded(tmp_path, monkeypatch, {"a.jpg": _jpeg_maker(a)}, ("--distance", "0"))
    called = []
    monkeypatch.setattr(tr, "_decode_jxl_for_verify", lambda *x, **k: called.append(x))
    stats = _gate(args)
    assert stats["deleted"] == 1 and not called, caplog.text


# ------------------------------------------ the 16-bit PNG export gate (U-06)

def _master(path: Path, arr, distance="0"):
    import imagecodecs
    import subprocess
    path.parent.mkdir(parents=True, exist_ok=True)
    png = path.with_suffix(".src.png")
    png.write_bytes(imagecodecs.png_encode(arr))
    subprocess.run(["cjxl", str(png), str(path), "-d", distance, "--container=1"],
                   check=True, capture_output=True)
    png.unlink()


def _export_run(tmp_path, monkeypatch, masters):
    src = tmp_path / HOSTILE / "jxl"
    for name, (arr, dist) in masters.items():
        _master(src / name, arr, dist)
    seen = {}
    monkeypatch.setattr(tr, "_delete_converted_sources", lambda *a: seen.setdefault("args", a))
    monkeypatch.setattr(sys, "argv", ["jxl_jpeg_transcoder.py", str(src), "--mode", "0",
                                      "--workers", "1", "--force-convert", "--format", "png",
                                      "--bit-depth", "16", "--delete-source",
                                      "--delete-confirm-off"])
    try:
        tr.main()
    except SystemExit:
        pass
    monkeypatch.undo()
    assert "args" in seen
    for key in tr._delete_stats:
        tr._delete_stats[key] = 0
    return src, seen["args"]


def _gate_damages(data: bytes):
    """gate_test.py of the cross-review, on a PNG this tool wrote."""
    spans = _idat_spans(data)
    i, n = spans[len(spans) // 2]
    out = {}
    b = bytearray(data)
    b[i + 8 + 100] ^= 0x10
    out["bitflip"] = bytes(b)
    b = bytearray(data)
    b[i + 8:i + 8 + min(n, 4096)] = b"\x00" * min(n, 4096)
    out["zeroed"] = bytes(b)
    if len(spans) > 2:
        out["middle_idats_gone"] = data[:spans[1][0]] + data[spans[-1][0]:]
    out["cut60_tail"] = data[: int(len(data) * .6)] + data[-65536:]
    return out


@needs_tools
def test_sound_png_exports_delete_their_jxl(tmp_path, monkeypatch, caplog):
    """No false KEEP: 16-bit lossless and lossy masters, an 8-bit lossy
    master asked for a 16-bit PNG (djxl's PAM keeps 8 bits: decoded again at
    16), RGBA."""
    masters = {
        "ll16.jxl": (_noise(300, 400, 3, np.uint16), "0"),
        "ly16.jxl": (_noise(300, 400, 3, np.uint16), "1"),
        "ly8.jxl": (_noise(100, 120, 3), "1"),
        "rgba16.jxl": (_noise(50, 60, 4, np.uint16), "0"),
    }
    src, args = _export_run(tmp_path, monkeypatch, masters)
    stats = _gate(args)
    assert stats["deleted"] == len(masters), caplog.text
    assert sorted(p.name for p in src.iterdir()) == sorted(
        n.replace(".jxl", ".png") for n in masters)


@needs_tools
@pytest.mark.parametrize("damage", ["bitflip", "zeroed", "middle_idats_gone", "cut60_tail"])
def test_damaged_png_export_keeps_its_jxl(tmp_path, monkeypatch, caplog, damage):
    """U-06: the export damaged between its write and the gate. Before: the
    gate found 'IEND' in the tail and deleted the JXL."""
    src, args = _export_run(tmp_path, monkeypatch,
                            {"m.jxl": (_noise(300, 400, 3, np.uint16), "0")})
    png = src / "m.png"
    damaged = _gate_damages(png.read_bytes())
    if damage not in damaged:
        pytest.skip("too few IDAT chunks for this damage")
    st = png.stat()
    png.write_bytes(damaged[damage])
    os.utime(png, ns=(st.st_atime_ns, st.st_mtime_ns))
    stats = _gate(args)
    assert stats["deleted"] == 0 and stats["kept"] == 1, caplog.text
    assert (src / "m.jxl").exists()


@needs_tools
def test_png_export_record_and_pixels(tmp_path, monkeypatch, caplog):
    """(a) a whole PNG whose image data is not what was written (another
    valid image under the same marks) and (b) a PNG whose pixels are not the
    JXL's: both keep the JXL."""
    import imagecodecs
    src, args = _export_run(tmp_path, monkeypatch,
                            {"m.jxl": (_noise(60, 80, 3, np.uint16), "0"),
                             "n.jxl": (_noise(60, 80, 3, np.uint16, seed=2), "0")})
    png = src / "m.png"
    data = png.read_bytes()
    spans = _idat_spans(data)
    other = imagecodecs.png_encode(_noise(60, 80, 3, np.uint16, seed=3))
    o_spans = _idat_spans(other)
    new_idats = b"".join(other[i:i + 12 + n] for i, n in o_spans)
    png.write_bytes(data[:spans[0][0]] + new_idats + data[spans[-1][0] + 12 + spans[-1][1]:])
    assert common._png_structure_problem(png) is None
    real = tr._decode_jxl_for_verify

    def off_by_one(path, *a, **k):
        arr = real(path, *a, **k)
        if Path(path).name == "n.jxl":
            arr = arr.copy()
            arr[0, 0, 0] ^= 1
        return arr
    monkeypatch.setattr(tr, "_decode_jxl_for_verify", off_by_one)
    stats = _gate(args)
    assert stats["deleted"] == 0 and stats["kept"] == 2, caplog.text
    assert "its image data is not what was written" in caplog.text
    assert "its pixels differ from the JXL's" in caplog.text


# ------------------------------------------------ the checker's corrections
# Each fails on a0d5464 (the round's first commit) and passes now.

def _photo_jpeg(**kw):
    """A sound 320x240 JPEG (bytes) with a smooth picture and a little noise."""
    import io
    from PIL import Image
    y, x = np.mgrid[0:240, 0:320]
    a = np.stack([(x * 255 // 320), (y * 255 // 240), ((x + y) % 256)], -1)
    a = (a + np.random.default_rng(1).integers(0, 12, a.shape)).clip(0, 255).astype(np.uint8)
    b = io.BytesIO()
    Image.fromarray(a).save(b, "JPEG", **({"quality": 90} | kw))
    return b.getvalue()


@needs_tools
def test_b1_a_motion_photo_tail_is_not_damage(tmp_path):
    """B-1: 5 MB after the EOI (a Motion Photo's video) is "too much tail
    data" for a jbrd; the probe stores none (--allow_jpeg_reconstruction=0)."""
    tr.setup_logger()
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    p = d / "motion.jpg"
    p.write_bytes(_photo_jpeg() + os.urandom(5 * 1024 * 1024))
    assert tr._jpeg_structure_problem(p) is None
    cut = d / "motion_cut.jpg"
    data = _photo_jpeg()
    cut.write_bytes(data[: len(data) * 6 // 10] + os.urandom(5 * 1024 * 1024))
    assert tr._jpeg_structure_problem(cut)


def _long_dir(base: Path) -> Path:
    """A folder whose path is 260 characters or more (Python opens it when
    Windows' long paths are on; ImageMagick does not)."""
    deep = base
    while len(str(deep)) < 262:
        deep = deep / ("d" * 40)
    try:
        os.makedirs(deep)
    except OSError as e:
        pytest.skip(f"this Windows cannot make a long path ({e})")
    return deep


@needs_tools
@needs_magick
@pytest.mark.skipif(os.name != "nt", reason="MAX_PATH is Windows'")
def test_b2_a_jpeg_on_a_long_path_is_checked(tmp_path, monkeypatch):
    """B-2: ImageMagick does not open every path of 260 characters or more
    (measured: it fails on the owner's E:, opens on C:, likely by 8.3 short
    names); such a file goes through its stdin. Sound: None; zeros only libjpeg finds:
    damage."""
    tr.setup_logger()
    deep = _long_dir(tmp_path / "long [x] 100%off %d")
    good = _jpeg(tmp_path / "short" / "ok.jpg").read_bytes()
    (deep / "deep.jpg").write_bytes(good)
    # The zeros that cjxl's probe reads without a word: only libjpeg, here
    # through stdin, finds them.
    (deep / "deep_zeroed.jpg").write_bytes(_damaged_jpegs(good)[0]["zeroed_mid"])
    assert len(str(deep / "deep.jpg")) >= 260
    seen = []
    real = tr._run_captured

    def rec(cmd, *a, **k):
        seen.append((list(cmd), k.get("input") is not None))
        return real(cmd, *a, **k)
    monkeypatch.setattr(tr, "_run_captured", rec)
    assert tr._jpeg_structure_problem(deep / "deep.jpg") is None
    why = tr._jpeg_structure_problem(deep / "deep_zeroed.jpg")
    assert why and "Corrupt JPEG data" in why, why
    magick = [s for s in seen if s[0][0] == "magick"]
    assert magick and all(cmd == ["magick", "jpeg:-", "null:"] and fed
                          for cmd, fed in magick), magick
    # A short path is still named on the command line.
    seen.clear()
    assert tr._jpeg_structure_problem(tmp_path / "short" / "ok.jpg") is None
    assert [c for c, _ in seen if c[0] == "magick"] == [
        ["magick", str(tmp_path / "short" / "ok.jpg"), "null:"]]


@needs_tools
@needs_magick
def test_b3_a_benign_libjpeg_line_is_not_damage(tmp_path):
    """B-3: libjpeg's "Invalid SOS parameters for sequential JPEG" (a scan
    header with Se other than 63, written by many phones) is benign; its
    other lines stay damage."""
    import subprocess
    tr.setup_logger()
    base = _photo_jpeg()
    i = base.find(b"\xff\xda")
    n = struct.unpack(">H", base[i + 2:i + 4])[0]
    b = bytearray(base)
    assert b[i + 2 + n - 2] == 63
    b[i + 2 + n - 2] = 0
    p = tmp_path / HOSTILE / "bad_sos_se0.jpg"
    p.parent.mkdir(parents=True)
    p.write_bytes(bytes(b))
    said = subprocess.run(["magick", str(p), "null:"], capture_output=True).stderr
    assert b"Invalid SOS parameters" in said        # the test proves something
    assert tr._jpeg_structure_problem(p) is None
    assert common._LIBJPEG_BENIGN[0].search("Corrupt JPEG data: 15 extraneous bytes") is None


@needs_tools
@needs_magick
def test_b4_a_411_jpeg_goes_to_libjpeg(tmp_path):
    """B-4: cjxl cannot rebuild a 4:1:1 JPEG bit for bit; such a JPEG is
    checked by ImageMagick only. Sound: None; zeros in its scan: damage."""
    import imagecodecs
    tr.setup_logger()
    y, x = np.mgrid[0:240, 0:320]
    a = np.stack([(x * 255 // 320), (y * 255 // 240), ((x + y) % 256)], -1).astype(np.uint8)
    good = imagecodecs.jpeg_encode(a, level=90, subsampling="411")
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    p = d / "s411.jpg"
    p.write_bytes(good)
    assert common._jpeg_odd_sampling(p) is True
    assert common._jpeg_odd_sampling(_jpeg(d / "s420.jpg", a, subsampling=2)) is False
    assert tr._jpeg_structure_problem(p) is None
    sos = good.rfind(b"\xff\xda")
    mid = sos + (len(good) - sos) // 2
    z = d / "s411_zeroed.jpg"
    z.write_bytes(good[:mid] + b"\x00" * 2048 + good[mid + 2048:])
    why = tr._jpeg_structure_problem(z)
    assert why and "does not decode cleanly" in why, why


@needs_tools
def test_b4_a_progressive_jpeg_with_restart_every_row_is_not_called_damaged(tmp_path):
    """B-4: cjxl refuses a sound progressive JPEG with a restart marker every
    row with the words of real damage; it stays an error, said honestly:
    it cannot be proven whole, not "damaged"."""
    tr.setup_logger()
    src = tmp_path / HOSTILE / "prog_restart.jpg"
    src.parent.mkdir(parents=True)
    src.write_bytes(_photo_jpeg(quality=85, progressive=True, restart_marker_rows=1))
    why = tr._jpeg_structure_problem(src)
    assert why and why.startswith(tr._JPEG_UNPROVEN), why
    assert "cannot rebuild bit for bit" in why
    final = src.with_suffix(".jxl")
    res = tr.encode_to_jxl(src, final, final, effort=3, distance=1.0,
                           reconvert_val=True, smart=False)
    assert res[1] == "error" and "the image cannot be proven whole" in res[2], res
    assert "damaged or cut short" not in res[2]
    assert not final.exists() and src.exists()


def _sbit_png(arr, depth, sig):
    return _png(arr, depth, 2, extra=_chunk(b"sBIT", bytes([sig] * 3)))


@needs_tools
def test_m2_a_png_with_sbit_compares_at_its_significant_bits(tmp_path, monkeypatch, caplog):
    """M-2: cjxl keeps a PNG's sBIT bits only ("12-bit RGB"); at d=0 the JXL
    gives the same picture at that precision (1 off at most: the rounding of
    a value padded with zeros), and the PNG is deleted."""
    v12 = np.random.default_rng(3).integers(0, 4096, (40, 50, 3))
    v5 = np.random.default_rng(4).integers(0, 32, (40, 50, 3))

    def maker(data):
        def make(path):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return make
    files = {
        "s12_shift.png": maker(_sbit_png((v12 << 4).astype(np.uint16), 16, 12)),
        "s12_repl.png": maker(_sbit_png(((v12 << 4) | (v12 >> 8)).astype(np.uint16), 16, 12)),
        "s5_shift.png": maker(_sbit_png((v5 << 3).astype(np.uint8), 8, 5)),
    }
    src, args = _recorded(tmp_path, monkeypatch, files, ("--distance", "0"))
    stats = _gate(args)
    assert stats["deleted"] == 3, caplog.text


@needs_tools
def test_m2_sbit_does_not_hide_another_picture(tmp_path, monkeypatch, caplog):
    """The sBIT allowance is one step at the significant precision: a JXL
    whose pixel differs in its high bits still keeps the PNG."""
    v12 = np.random.default_rng(3).integers(0, 4096, (40, 50, 3))
    a = (v12 << 4).astype(np.uint16)
    b = a.copy()
    b[20, 25, 0] ^= 0x4000
    other = tmp_path / "other.png"
    other.write_bytes(_sbit_png(b, 16, 12))
    src = tmp_path / HOSTILE / "in"
    src.mkdir(parents=True)
    (src / "s12.png").write_bytes(_sbit_png(a, 16, 12))
    _swap_source_in_cjxl(monkeypatch, other)
    seen = {}
    monkeypatch.setattr(tr, "_delete_converted_sources", lambda *x: seen.setdefault("args", x))
    monkeypatch.setattr(sys, "argv", ["jxl_jpeg_transcoder.py", str(src), "--mode", "0",
                                      "--workers", "1", "--force-convert", "--distance", "0",
                                      "--delete-source", "--delete-confirm-off"])
    try:
        tr.main()
    except SystemExit:
        pass
    monkeypatch.undo()
    for key in tr._delete_stats:
        tr._delete_stats[key] = 0
    stats = _gate(seen["args"])
    assert stats["deleted"] == 0, caplog.text
    _caught_at_encode(src, "s12.png", caplog, "not even at the 12 significant bits")


def _apng(frames):
    import imagecodecs
    return imagecodecs.apng_encode(np.stack(frames), delay=100)


def _frames(seed=1):
    rng = np.random.default_rng(seed)
    base = rng.integers(0, 256, (60, 80, 3)).astype(np.uint8)
    out = []
    for i in range(3):
        f = base.copy()
        f[10 * i:10 * i + 15, 5:40] = 255 - f[10 * i:10 * i + 15, 5:40]
        out.append(f)
    return out


@needs_tools
def test_m3_every_frame_of_an_apng_is_compared(tmp_path, monkeypatch, caplog):
    """M-3: an APNG's JXL is an animation: every frame is compared. A sound
    one (lossless and lossy) is deleted; a JXL whose third frame is another
    picture keeps the APNG (before, frame 0 alone was compared)."""
    def maker(data):
        def make(path):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return make
    # Round 124: the transcoder's lossy floor is 25 dB; noise at d=1 gives
    # 20-21 dB, so a sound JXL of these noise pictures is made at d=0.2.
    for dist in ("0", "0.2"):
        src, args = _recorded(tmp_path / f"d{dist}", monkeypatch,
                              {"anim.png": maker(_apng(_frames()))}, ("--distance", dist))
        assert tr._jxl_is_animation(src / "anim.jxl")
        stats = _gate(args)
        assert stats["deleted"] == 1, caplog.text
    frames = _frames()
    bad = [f.copy() for f in frames]
    bad[2][:] = 255 - bad[2]
    other = tmp_path / "other.png"
    other.write_bytes(_apng(bad))
    src = tmp_path / HOSTILE / "in"
    src.mkdir(parents=True)
    (src / "anim.png").write_bytes(_apng(frames))
    _swap_source_in_cjxl(monkeypatch, other)
    seen = {}
    monkeypatch.setattr(tr, "_delete_converted_sources", lambda *x: seen.setdefault("args", x))
    monkeypatch.setattr(sys, "argv", ["jxl_jpeg_transcoder.py", str(src), "--mode", "0",
                                      "--workers", "1", "--force-convert", "--distance", "0",
                                      "--delete-source", "--delete-confirm-off"])
    try:
        tr.main()
    except SystemExit:
        pass
    monkeypatch.undo()
    for key in tr._delete_stats:
        tr._delete_stats[key] = 0
    stats = _gate(seen["args"])
    assert stats["deleted"] == 0, caplog.text
    _caught_at_encode(src, "anim.png", caplog, "the JXL is not this picture")
