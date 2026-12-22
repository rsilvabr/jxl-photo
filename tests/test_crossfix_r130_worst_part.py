"""Round 130 (2.31.3-dev4), #1131: the lossy pixel check asks for the worst
64 x 64 part of the picture too -- a grey strip or a swapped corner left 45 dB
of the whole and passed -- and #1132: the transcoder's floor above distance 1
no longer refuses a grainy scan."""
import shutil
import subprocess

import numpy as np
import pytest

from _r129_helpers import own
from _r130_helpers import (DELETE, FAST, FIXTURES, HOSTILE, load, needs_tools, run, scene, set_date,
                           write_png, write_tiff)

BIG = scene(1, 512, 768)


def u16(a):
    return (np.clip(a, 0, 1) * 65535).round().astype(np.uint16)


# ------------------------------------------------ the numbers

def _old_stats(src, dec):
    a, b = src.astype(np.float64), dec.astype(np.float64)
    return a.mean(), b.mean(), ((a - b) ** 2).mean()


@pytest.mark.parametrize("shape", [
    (512, 768, 3), (512, 768), (512, 768, 4), (1100, 70, 3), (70, 1100, 3), (63, 63, 3),
    (64, 64), (65, 65, 3), (127, 127, 3), (128, 128, 4), (575, 640, 3), (1, 1, 3), (3, 200, 2),
    (4, 90, 130, 3)], ids=str)
def test_the_worst_tile_and_the_three_numbers_that_exist(shape):
    """One wrong pixel block at the first, a middle and the last place."""
    com = load("jxl_photo_common")
    rng = np.random.default_rng(4)
    src = rng.integers(0, 65536, shape, dtype=np.uint16)
    dec = np.clip(src.astype(int) + rng.integers(-40, 41, shape), 0, 65535).astype(np.uint16)
    mean, dmean, mse, worst = com._pixel_stats(src, dec)
    assert np.allclose((mean, dmean, mse), _old_stats(src, dec), rtol=1e-12)
    assert mse * .8 <= worst <= 40 ** 2
    assert com._pixel_stats(src, src)[2:] == (0, 0)
    h, w = shape[-3:-1] if len(shape) > 2 else shape
    for y, x in ((0, 0), (h // 2, w // 2), (h - 1, w - 1), (0, w - 1), (h - 1, 0)):
        bad = src.copy()
        if len(shape) > 2:
            bad[..., y, x, :] ^= 0x8000
        else:
            bad[y, x] ^= 0x8000
        _m, _d, whole, worst = com._pixel_stats(src, bad)
        # At most 127 x 127 pixels are one tile, at least the whole picture's.
        assert whole <= worst * (1 + 1e-9)
        assert worst >= 32768.0 ** 2 / (127 * 127) - 1


def test_the_floors():
    com = load("jxl_photo_common")

    def error(db):
        return 65535.0 ** 2 / 10 ** (db / 10)
    for d, floor in ((0.05, 23), (0.1, 23), (0.2, 21), (0.25, 21)):
        assert com._wrong_part(error(floor + .1), d) is None
        said = com._wrong_part(error(floor - .1), d)
        assert f"below the {floor:.1f} dB floor of a part" in said
        assert "if the picture is right, encode this file with --distance 0" in said
    for d in (0.26, 0.5, 1, 3, None, "?", float("nan")):
        assert com._wrong_part(error(3), d) is None
    assert com._wrong_part(0, 0.1) is None


# ------------------------------------------------ honest pictures

def _with(patch, size=160):
    y, x = np.mgrid[0:512, 0:768].astype(float)
    r = np.random.default_rng(3)
    a = np.stack([.45 + .3 * np.sin(x / 90 + c) * np.cos(y / 70 - c) for c in range(3)], -1)
    a = a + r.normal(0, .003, a.shape)
    a[96:96 + size, 128:128 + size] = patch(size, r)
    return np.clip(a, 0, 1)


def _stripes(n, _r):
    p = np.zeros((n, n, 3))
    for c in range(3):
        p[:, c::3, c] = .95
    p[::4] = 0
    return p


def _halftone(n, _r):
    yy, xx = np.mgrid[0:n, 0:n]
    p = np.ones((n, n, 3))
    for c, angle in enumerate((15, 75, 0)):
        t = np.deg2rad(angle)
        u, v = xx * np.cos(t) + yy * np.sin(t), -xx * np.sin(t) + yy * np.cos(t)
        p[..., c] = (np.cos(2 * np.pi * u / 3) + np.cos(2 * np.pi * v / 3)) > .2
    return p


HARD = {"an_led_wall": _stripes, "halftone": _halftone,
        "colour_dots": lambda n, r: (r.random((n, n, 3)) > .5).astype(float),
        "colour_grain": lambda n, r: .5 + r.normal(0, .3, (n, n, 3))}


@needs_tools
@pytest.mark.parametrize("distance", ["0.05", "0.1", "0.25", "0.5", "1"])
@pytest.mark.parametrize("kind", sorted(HARD))
def test_a_part_of_hard_colour_detail_is_archived(tmp_path, kind, distance):
    """The second opinion's pictures: one region of pixel-sized colour detail,
    the hardest there is for cjxl (22.9 dB at 0.25). None is refused, and the
    TIFF goes where the distance is an archive's (MASTER_MAX_DISTANCE)."""
    d = tmp_path / HOSTILE
    t = write_tiff(d / "a.tif", _with(HARD[kind]), taken="2024:01:01 10:00:00")
    rc, out = run(tmp_path, "jxl_tiff_encoder", d, "--mode", "8", "--distance", distance,
                  "--effort", "7", "--no-preflight", "--verify-roundtrip", *DELETE)
    assert rc == 0 and (d / "a.jxl").exists() and "FAILED" not in out, out[-3000:]
    assert t.exists() == (float(distance) > 0.1), out[-3000:]


# ------------------------------------------------ planted damage

def _grey(a):
    a[128:168, 128:192] = 32768


def _shift(a):
    a[128:160, 128:192] = np.roll(a[128:160, 128:192], 16, axis=1)


def _corner(a):
    a[:18, :18] = 0


def _swap(a):
    a[-48:, -56:] = a[-48:, -56:, ::-1]


def _no_red(a):
    a[-36:, -36:, 0] = 0


def _group(a):
    a[128:152, 128:192] = a[384:408, 640:704]


DAMAGE = {f.__name__[1:]: f for f in (_grey, _shift, _corner, _swap, _no_red, _group)}


@pytest.mark.parametrize("damage", sorted(DAMAGE))
def test_the_planted_damage_hides_in_the_whole(damage):
    """Else the tests below would prove nothing: over the 32 dB of the whole
    picture, its worst part under 21."""
    a = u16(BIG)
    b = a.copy()
    DAMAGE[damage](b)
    whole, worst = (10 * np.log10(65535.0 ** 2 / x)
                    for x in load("jxl_photo_common")._pixel_stats(a, b)[2:])
    assert whole > 32.5 and worst < 20.5, (whole, worst)


def _damaged_encode(tmp_path, monkeypatch, damage, distance, *args):
    """The encoder in process, cjxl given a picture with one wrong part."""
    d = tmp_path / HOSTILE
    t = write_tiff(d / "a.tif", BIG, taken="2024:01:01 10:00:00")
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    enc = own("jxl_tiff_encoder")
    real = enc.make_png_bytes

    def bad(img, *a, **k):
        img = img.copy()
        if img.shape[:2] == BIG.shape[:2]:
            DAMAGE[damage](img)
        return real(img, *a, **k)
    monkeypatch.setattr(enc, "make_png_bytes", bad)
    monkeypatch.setattr("sys.argv", ["jxl_tiff_encoder.py", str(d), "--mode", "8", "--distance",
                                     distance, *FAST, *args])
    code = 0
    try:
        enc.main()
    except SystemExit as e:
        code = e.code
    log = max((tmp_path / "logs").rglob("*.log"), key=lambda p: p.stat().st_mtime)
    return enc, code, t, log.read_text("utf-8")


@needs_tools
@pytest.mark.parametrize("distance", ["0.05", "0.1"])
@pytest.mark.parametrize("damage", sorted(DAMAGE))
def test_a_wrong_part_never_costs_the_tiff(tmp_path, monkeypatch, damage, distance):
    _enc, code, t, out = _damaged_encode(tmp_path, monkeypatch, damage, distance, *DELETE)
    assert code == 1 and t.exists(), out[-3000:]
    assert "round-trip verification FAILED on page 0" in out
    assert "a part of the picture is not the same" in out
    assert not (t.parent / "a.jxl").exists()
    assert (t.parent / "a_jxlphoto-error.jxl").exists()


@needs_tools
def test_the_words_of_a_wrong_part(tmp_path, monkeypatch):
    _enc, code, t, out = _damaged_encode(tmp_path, monkeypatch, "grey", "0.1", *DELETE)
    assert code == 1 and "a part of the picture is not the same (its worst part" in out
    assert "if the picture is right, encode this file with --distance 0" in out


@needs_tools
def test_a_wrong_part_with_verify_roundtrip(tmp_path, monkeypatch):
    """photo-backup's way (JP-20): the page's error, no JXL, its words kept."""
    _enc, code, t, out = _damaged_encode(tmp_path, monkeypatch, "grey", "0.1",
                                         "--verify-roundtrip")
    assert code == 1 and t.exists() and "round-trip verification" in out, out[-3000:]
    assert "a part of the picture is not the same" in out
    assert not (t.parent / "a.jxl").exists()


@needs_tools
def test_a_wrong_part_of_an_existing_jxl(tmp_path, monkeypatch):
    """--delete-skipped: the TIFF stays, nothing is renamed."""
    _enc, code, t, out = _damaged_encode(tmp_path, monkeypatch, "grey", "0.1")
    assert code == 0, out[-3000:]
    set_date(t.parent / "a.jxl", 0)
    before = (t.parent / "a.jxl").read_bytes()
    rc, out = run(tmp_path, "jxl_tiff_encoder", t.parent, "--mode", "8", "--sync", "--distance",
                  "0.1", *FAST, *DELETE, "--delete-skipped")
    assert t.exists() and (t.parent / "a.jxl").read_bytes() == before, (rc, out[-3000:])
    assert "a part of the picture is not the same" in out
    assert sorted(p.suffix for p in t.parent.iterdir()
                  if p.is_file() and p.suffix != ".txt") == [".jxl", ".tif"]


@needs_tools
def test_who_asks_and_who_does_not(tmp_path, monkeypatch):
    """The comparisons where a "no" lets a file go over another one, or whose
    archive's distance is not known, never ask for the part (min_psnr); above
    0.25 nobody does."""
    enc, code, t, _out = _damaged_encode(tmp_path, monkeypatch, "grey", "0.1")
    j = t.parent / "a.jxl"
    assert enc._verify_roundtrip_page(t, 0, j, 0.1)[0] is False
    assert enc._verify_roundtrip_page(t, 0, j, 0.25)[0] is False
    for d, k in ((0.1, {"min_psnr": enc.ADOPT_MIN_PSNR}), (1.0, {"min_psnr": 20}), (0.5, {}),
                 (1.0, {})):
        ok, detail = enc._verify_roundtrip_page(t, 0, j, d, **k)
        assert ok, detail
    rec = own("jxl_recompressor")
    good = t.parent / "good.jxl"
    subprocess.run(["djxl", str(j), str(tmp_path / "x.png")], check=True, capture_output=True)
    assert run(tmp_path, "jxl_tiff_encoder", t, t.parent / "g", "--mode", "0", "--distance",
               "0.1", *FAST)[0] == 0
    (t.parent / "g" / "a.jxl").replace(good)
    assert rec._verify_roundtrip_jxl(good, good, 0.1, 0.1)[0]
    ok, detail = rec._verify_roundtrip_jxl(good, j, 0.1, 0.1)
    assert not ok and "a part of the picture is not the same" in detail
    assert rec._verify_roundtrip_jxl(good, j, 0.1, 0.5)[0]


def test_the_flag_that_is_right_for_the_file(tmp_path):
    """A film scan and an 8-bit TIFF can have a distance of their own."""
    enc = own("jxl_tiff_encoder")
    t = tmp_path / "a.tif"
    assert enc._lossless_flag(t) == "--distance 0"
    enc.SCAN_DISTANCE, enc.CJXL_DISTANCE, enc.EIGHT_BIT_DISTANCE = 0.05, 0.1, 0.2
    enc._record_scan(t, "raw", None, 16)
    assert enc._lossless_flag(t) == "--scan-distance 0"
    enc._record_scan(t, None, None, 8)
    assert enc._lossless_flag(t) == "--eight-bit-distance 0"
    enc._record_scan(t, None, None, 16)
    assert enc._lossless_flag(t) == "--distance 0"


# ------------------------------------------------ the transcoder

@needs_tools
@pytest.mark.skipif(not FIXTURES.exists(), reason="the owner's photos")
def test_a_real_scan_converts_at_a_far_distance(tmp_path):
    """The JPEG round 126 used for "below the floor"."""
    d = tmp_path / HOSTILE
    d.mkdir()
    name = "orientation0_line__1655120621225"
    shutil.copyfile(FIXTURES / "JPEG_varied" / f"{name}.jpg", d / f"{name}.jpg")
    rc, out = run(tmp_path, "jxl_jpeg_transcoder", d, "--mode", "8", "--force-convert",
                  "--distance", "15")
    assert rc == 0 and (d / f"{name}.jxl").exists(), out[-3000:]


def _jxl_of(tmp_path, png_bytes, distance):
    p, j = tmp_path / "x.png", tmp_path / "x.jxl"
    p.write_bytes(png_bytes)
    subprocess.run(["cjxl", str(p), str(j), "-d", distance, "-e", "3"], check=True,
                   capture_output=True)
    return j


@needs_tools
def test_the_transcoder_asks_by_its_distance(tmp_path):
    import imagecodecs
    tr = own("jxl_jpeg_transcoder")
    src = write_png(tmp_path / HOSTILE / "a.png", 1)
    src.write_bytes(imagecodecs.png_encode(u16(BIG)))
    a = u16(BIG)
    _grey(a)
    j = _jxl_of(tmp_path, imagecodecs.png_encode(a), "0.1")
    why = tr._converted_pixels_keep_reason(src, j, distance=0.1)
    assert why.startswith("KEEP (the JXL") and "a part of the picture is not the same" in why
    # A skipped file's distance is not known; above 0.25 there is no floor.
    assert tr._converted_pixels_keep_reason(src, j) is None
    assert tr._converted_pixels_keep_reason(src, j, distance=0.5) is None


@needs_tools
def test_the_colour_of_transparent_pixels_is_no_wrong_part(tmp_path):
    import imagecodecs
    tr = own("jxl_jpeg_transcoder")
    rgba = np.dstack([u16(BIG), np.full(BIG.shape[:2], 65535, np.uint16)])
    rgba[100:300, 100:300, 3] = 0
    src = tmp_path / "a.png"
    src.write_bytes(imagecodecs.png_encode(rgba))
    other = rgba.copy()
    other[100:300, 100:300, :3] = 65535 - other[100:300, 100:300, :3]
    j = _jxl_of(tmp_path, imagecodecs.png_encode(other), "0.1")
    assert tr._converted_pixels_keep_reason(src, j, distance=0.1) is None
    other[..., 3] = 65535 - rgba[..., 3]                        # another mask is another picture
    j = _jxl_of(tmp_path, imagecodecs.png_encode(other), "0.1")
    assert tr._converted_pixels_keep_reason(src, j, distance=0.1)


@needs_tools
@pytest.mark.parametrize("distance", ["3", "10"])
def test_a_grainy_scan_converts_at_a_far_distance(tmp_path, distance):
    """24.6 dB at 3 on a real one: "the JXL is not this picture", exit 1."""
    d = tmp_path / HOSTILE
    grain = np.random.default_rng(5).normal(0, .085, BIG.shape)
    import imagecodecs
    src = write_png(d / "a.png", 1)
    src.write_bytes(imagecodecs.png_encode((np.clip(BIG * .5 + .25 + grain, 0, 1) * 255
                                            ).round().astype(np.uint8)))
    rc, out = run(tmp_path, "jxl_jpeg_transcoder", d, "--mode", "8", "--force-convert",
                  "--distance", distance, *DELETE)
    assert rc == 0 and (d / "a.jxl").exists() and not src.exists(), out[-3000:]


@needs_tools
def test_another_picture_is_still_refused_at_a_far_distance(tmp_path):
    import imagecodecs
    tr = own("jxl_jpeg_transcoder")
    src = tmp_path / "a.png"
    src.write_bytes(imagecodecs.png_encode(u16(BIG)))
    j = _jxl_of(tmp_path, imagecodecs.png_encode(u16(scene(2, 512, 768))), "3")
    why = tr._converted_pixels_keep_reason(src, j, distance=3)
    assert "below the 18.0 dB floor" in why
