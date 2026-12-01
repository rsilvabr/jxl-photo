#!/usr/bin/env python3
"""The small code round of 2026-12-01 (AI_tools/261201_Opus_plan_small-code-round.md).

  item 1  D50_PATCH_MODE ships "off": a lossless master keeps the TIFF's
          profile byte for byte; an invalid mode leaves the profile alone;
          the wizard sends the encoder's own default.
  item 2  _iccp_refused also knows libjxl's own refusal
          ("JxlEncoderSetICCProfile() failed."): a profile whose header
          illuminant is far from D50 still gives a lossless master, its
          profile in XMP only.
  item 5  --help texts follow the code (restamp refusals, PNG depth).
  item 6  the transcoder's CONVERT_OUTPUT_FOLDER names the convert path's
          mode 1/3 folder ("" = the direction's own).
  item 7  the wizard's verify question no longer says "Roughly doubles".
  item 9  --summary-json is listed in the four scripts' --help.

Real cjxl/djxl/exiftool where marked; every fixture in a hostile folder
(Japanese, [ ], a space, '%').

Pre-fix proof: extract the base commit whole (git archive) into a folder,
copy this file (and the edited tests) into its tests/, run it there.
"""

import base64
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import jxl_jpeg_transcoder as tr  # noqa: E402
import jxl_recompressor as rec  # noqa: E402
import jxl_tiff_decoder as dec  # noqa: E402
import jxl_tiff_encoder as enc  # noqa: E402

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


def _env(tmp_path, settings=""):
    for sub in ("logs", "appdata"):
        (tmp_path / sub).mkdir(exist_ok=True)
    return {**os.environ, "JXLPHOTO_SETTINGS": settings, "JXLPHOTO_JXL_THUMB": "0",
            "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"),
            "APPDATA": str(tmp_path / "appdata"), "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1"}


def _run(tmp_path, script, *args, settings=""):
    r = subprocess.run([sys.executable, str(REPO / script)] + [str(a) for a in args],
                       env=_env(tmp_path, settings), capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=900)
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def _encode(tmp_path, src, out, distance="0", *extra):
    return _run(tmp_path, "jxl_tiff_encoder.py", src, out, "--mode", "0",
                "--distance", distance, "--scan-distance", distance,
                "--eight-bit-distance", distance, "--workers", "1", *extra)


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


def _relation(tmp_path, path):
    rel = _exiftool(tmp_path, path, "-XMP-dc:Relation").get("Relation") or []
    return rel if isinstance(rel, list) else [rel]


def _pixels(h, w, c=3, seed=0, dtype=np.uint16):
    """Gradient + grain (lesson L5: noise alone falls under the 20 dB check)."""
    rng = np.random.default_rng(seed)
    mx = 65535 if dtype == np.uint16 else 255
    y = np.linspace(0.1, 0.9, h)[:, None, None]
    x = np.linspace(0.0, 0.08, w)[None, :, None]
    a = (y + x) * mx + rng.normal(0, mx * 0.004, (h, w, c))
    a = a.clip(0, mx).astype(dtype)
    return a[:, :, 0] if c == 1 else a


def _srgb_with_header(illuminant_hex=None, z_hex=None) -> bytes:
    """Pillow's sRGB profile, Profile ID zeroed ("not computed"), with the
    header illuminant (bytes 68-79) or its Z (76-79) replaced."""
    from PIL import ImageCms
    p = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    assert bytes(p[68:80]) == bytes.fromhex("0000f6d6000100000000d32d")
    p[84:100] = bytes(16)
    if illuminant_hex:
        p[68:80] = bytes.fromhex(illuminant_hex)
    if z_hex:
        p[76:80] = bytes.fromhex(z_hex)
    return bytes(p)


def _kodak_like() -> bytes:
    p = _srgb_with_header(z_hex="0000d32b")           # Z -2, Kodak's ProPhoto.icm
    assert enc._d50_near_miss(p) is True
    return p


def _tiff_tag(path, code):
    with tifffile.TiffFile(str(path)) as t:
        tag = t.pages[0].tags.get(code)
        return None if tag is None else tag.value


# ------------------------------------------------------------------ item 1
@real
def test_i1_default_off_keeps_the_tiffs_profile_in_the_lossless_codestream(tmp_path):
    p = _kodak_like()
    src = _folder(tmp_path, "pct", "TIFF16")
    tif = src / "DSC_0001 (2).tif"
    px = _pixels(40, 48)
    tifffile.imwrite(str(tif), px, photometric="rgb", metadata=None, iccprofile=p)
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out, "0")      # no --d50-patch: the default
    assert rc == 0, log
    master = out / "DSC_0001 (2).jxl"
    assert master.is_file(), log
    plain = tmp_path / "ascii_out"
    plain.mkdir()
    r = subprocess.run(["djxl", str(master), str(plain / "o.png"),
                        f"--orig_icc_out={plain / 'o.icc'}"],
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
    assert r.returncode == 0, r.stderr
    assert (plain / "o.icc").read_bytes() == p
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, out, back)
    assert rc == 0, log
    assert np.array_equal(tifffile.imread(str(back / tif.name)), px)
    assert bytes(_tiff_tag(back / tif.name, 34675)) == p


def test_i1_an_invalid_mode_leaves_the_profile_as_it_is(monkeypatch):
    monkeypatch.setattr(enc, "D50_PATCH_MODE", "bogus")
    assert enc.should_apply_d50_patch(_kodak_like()) is False


def _load_wrapper():
    spec = importlib.util.spec_from_file_location(
        "scr261201_jxl_photo", str(REPO / "jxl_photo.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def menu(tmp_path, monkeypatch):
    wp = _load_wrapper()
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path",
                        lambda self: tmp_path / ".jxl_tools_config.json")
    monkeypatch.setattr(wp, "RICH_AVAILABLE", False)
    cfg = wp.ConfigManager()
    return wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg))


_STATUS = {k: True for k in
           ("cjxl", "djxl", "exiftool", "magick", "tifffile", "pillow", "imagecodecs")}


def test_i1_the_wizard_sends_the_encoders_default(menu):
    wf = dict(menu._new_workflow(), origin_format="tiff", dest_format="jxl",
              conversion_type="jxl_tiff_encoder", mode=1, staging="", input_dir="x")
    menu._review_init(wf, _STATUS)
    cmd = list(map(str, menu._review_command(wf)))
    assert cmd[cmd.index("--d50-patch") + 1] == enc.D50_PATCH_MODE == "off", cmd


# ------------------------------------------------------------------ item 2
class _R:
    def __init__(self, stderr, rc=1):
        self.returncode, self.stderr = rc, stderr


# The stderr measured on 2026-12-01 (cjxl v0.13.0, a far illuminant, lossless).
_SET_FAILED = ("JPEG XL encoder v0.13.0 5a7da83 [_AVX2_,SSE4,SSE2] {Clang 22.1.3}\n"
               "libpng warning: iCCP: profile 'ICC Profile': 0h: PCS illuminant is not D50\n"
               "Encoding [Modular, lossless, effort: 7]\n"
               "JxlEncoderSetICCProfile() failed.\n"
               "EncodeImageJXL() failed.\n")
_IN_A_PATH = "C:\\out\\JxlEncoderSetICCProfile() failed [x]\\a.jxl"


@pytest.mark.parametrize("stderr, lossy, icc, paths, rc, expected", [
    (_SET_FAILED, False, b"icc", (), 1, True),
    ("JxlEncoderSetICCProfile() failed.\nEncodeImageJXL() failed.\n", False, b"icc", (), 1, True),
    (_SET_FAILED, True, b"icc", (), 1, False),
    (_SET_FAILED, False, None, (), 1, False),
    (f"could not write {_IN_A_PATH}\nEncodeImageJXL() failed.\n", False, b"icc",
     (_IN_A_PATH,), 1, False),
    (_SET_FAILED, False, b"icc", (), 0, False),
])
def test_i2_jxlencoderseticcprofile_is_a_refused_profile(stderr, lossy, icc, paths, rc,
                                                         expected):
    assert enc._iccp_refused(_R(stderr, rc), lossy, icc, paths) is expected


# The review's R1 (measured 2026-12-01, cjxl v0.13.0): a TRUNCATED PNG
# carrying a near-D50 profile (D50_PATCH_MODE "off" leaves Kodak's
# ProPhoto.icm as it is, so libpng warns on every encode). Not a refusal: the
# page must stay an error, never be encoded again without its profile.
_PCS_NO_PIXELS = ("JPEG XL encoder v0.13.0 5a7da83 [_AVX2_,SSE4,SSE2] {Clang 22.1.3}\n"
                  "libpng warning: iCCP: profile 'ICC Profile': 0h: PCS illuminant is "
                  "not D50\nGetting pixel data failed.\n")


def test_i2_the_pcs_illuminant_warning_is_not_a_refusal():
    assert enc._iccp_refused(_R(_PCS_NO_PIXELS), False, b"icc", ()) is False


@pytest.mark.skipif(shutil.which("cjxl") is None, reason="needs cjxl")
def test_i2_a_truncated_png_with_a_near_d50_profile_is_no_refusal(tmp_path):
    png = enc.make_png_bytes(_pixels(48, 40), icc_bytes=_kodak_like())
    out = _folder(tmp_path, "pct", "JXL") / "DSC_0004 (2).jxl"
    r = subprocess.run(["cjxl", "-", str(out), "-d", "0", "--effort", "1"],
                       input=png[: len(png) // 2], capture_output=True, timeout=300)
    err = r.stderr.decode("utf-8", "replace")
    assert r.returncode != 0 and "getting pixel data failed" in err.lower(), err
    assert enc._iccp_refused(_R(err, r.returncode), False, b"icc", (out,)) is False, err
    # The same PNG whole is encoded: the warning alone never fails cjxl.
    r = subprocess.run(["cjxl", "-", str(out), "-d", "0", "--effort", "1"],
                       input=png, capture_output=True, timeout=300)
    assert r.returncode == 0, r.stderr


@real
def test_i2_a_far_illuminant_still_gives_a_lossless_master(tmp_path):
    p = _srgb_with_header(illuminant_hex="0000f35100010000000116cc")      # D65
    assert not enc._d50_near_miss(p)
    # Does this cjxl refuse it? (the environment's precondition)
    probe = tmp_path / "probe"
    probe.mkdir()
    (probe / "in.png").write_bytes(enc.make_png_bytes(_pixels(16, 16), icc_bytes=p))
    r = subprocess.run(["cjxl", str(probe / "in.png"), str(probe / "o.jxl"), "-d", "0"],
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
    if r.returncode == 0:
        pytest.skip("this cjxl accepts the profile")
    assert "jxlencoderseticcprofile" in r.stderr.decode("utf-8", "replace").lower()

    src = _folder(tmp_path, "pct", "TIFF16")
    tif = src / "DSC_0002 (2).tif"
    px = _pixels(40, 48, seed=2)
    tifffile.imwrite(str(tif), px, photometric="rgb", metadata=None, iccprofile=p)
    out = src.parent / "JXL"
    rc, log = _encode(tmp_path, src, out, "0", "--d50-patch", "off")
    assert rc == 0, log
    assert "refused the page's ICC profile" in log
    m = out / "DSC_0002 (2).jxl"
    tok = [t for t in _relation(tmp_path, m) if str(t).startswith("jxlphoto-iccprofile:")]
    assert tok and base64.b64decode(tok[0].split(":", 1)[1]) == p
    back = src.parent / "BACK"
    rc, log = _decode(tmp_path, out, back)
    assert rc == 0, log
    assert np.array_equal(tifffile.imread(str(back / tif.name)), px)
    assert bytes(_tiff_tag(back / tif.name, 34675)) == p


# ------------------------------------------------------------------ item 5
def _help_of(parser, flag):
    for a in parser._actions:
        if flag in a.option_strings:
            return a.help or ""
    raise AssertionError(flag)


def test_i5_help_texts_follow_the_code():
    ep = enc.build_parser()
    for flag in ("--restamp-moved", "--restamp-then-sync"):
        h = _help_of(ep, flag)
        assert "--delete-skipped" not in h, h
        assert "DELETE_SOURCE" in h, h
    tp = tr.build_parser()
    fmt = _help_of(tp, "--format")
    assert "defaults to 16-bit" not in fmt, fmt
    bd = _help_of(tp, "--bit-depth")
    assert "master" in bd and "default: 16" not in bd, bd


# ------------------------------------------------------------------ item 6
def _jpg(tmp_path, route="pct", name="DSC_0003 (2).jpg") -> Path:
    from PIL import Image
    d = _folder(tmp_path, route, "JPG [x]")
    f = d / name
    Image.fromarray(_pixels(24, 32, dtype=np.uint8)).save(str(f), quality=90)
    return f


def test_i6_the_setting_names_the_folder(tmp_path, monkeypatch):
    name = "書き出し [x] 100%off %d"
    monkeypatch.setattr(tr, "CONVERT_OUTPUT_FOLDER", name)
    jpg = _jpg(tmp_path)
    args = tr.build_parser().parse_args([str(jpg), "--mode", "1", "--force-convert"])
    assert tr._planned_output(jpg, args, lossless=False) == jpg.parent / name / (jpg.stem + ".jxl")


@pytest.mark.parametrize("mode", ["1", "3"])
def test_i6_default_keeps_the_direction_folders(tmp_path, mode):
    jpg = _jpg(tmp_path)
    args = tr.build_parser().parse_args([str(jpg), "--mode", mode, "--force-convert"])
    assert (tr._planned_output(jpg, args, lossless=False)
            == jpg.parent / tr.CONVERTED_JXL_FOLDER / (jpg.stem + ".jxl"))
    jxl = jpg.with_suffix(".jxl")
    jxl.write_bytes(b"\xff\x0a")
    args = tr.build_parser().parse_args([str(jxl), "--mode", mode, "--force-convert",
                                         "--decode", "--format", "jpeg"])
    out = tr._planned_output(jxl, args, lossless=False)
    assert out.parent == jxl.parent / tr.RECOVERED_JPEG_FOLDER, out


def test_i6_a_typed_output_name_wins(tmp_path, monkeypatch):
    monkeypatch.setattr(tr, "CONVERT_OUTPUT_FOLDER", "A")
    jpg = _jpg(tmp_path)
    args = tr.build_parser().parse_args([str(jpg), "--mode", "1", "--force-convert",
                                         "--output-name", "B [x]"])
    assert tr._planned_output(jpg, args, lossless=False) == jpg.parent / "B [x]" / (jpg.stem + ".jxl")


def test_i6_help_shows_a_percent_setting(monkeypatch):
    monkeypatch.setattr(tr, "CONVERT_OUTPUT_FOLDER", "JPG 100%off %d")
    assert "JPG 100%off %d" in " ".join(tr.build_parser().format_help().split())


@pytest.mark.skipif(any(shutil.which(t) is None for t in ("cjxl", "exiftool")),
                    reason="needs cjxl and exiftool")
def test_i6_overlay_moves_a_real_convert(tmp_path):
    jpg = _jpg(tmp_path)
    settings = tmp_path / ROUTES["pct"] / "設定 [x].json"
    settings.write_text(json.dumps({"jxl_jpeg_transcoder": {
        "CONVERT_OUTPUT_FOLDER": "JPG web [x] 100%off"}}, ensure_ascii=False),
        encoding="utf-8")
    rc, log = _run(tmp_path, "jxl_jpeg_transcoder.py", jpg.parent, "--mode", "1",
                   "--force-convert", "--distance", "1", "--workers", "1",
                   settings=str(settings))
    assert rc == 0, log
    assert (jpg.parent / "JPG web [x] 100%off" / (jpg.stem + ".jxl")).is_file(), log
    assert not (jpg.parent / tr.CONVERTED_JXL_FOLDER).exists(), log


# ------------------------------------------------------------------ item 7
def test_i7_no_roughly_doubles():
    assert "Roughly doubles" not in (REPO / "jxl_photo.py").read_text(encoding="utf-8")


# ------------------------------------------------------------------ item 9
@pytest.mark.parametrize("mod", [enc, dec, tr, rec], ids=["enc", "dec", "tr", "rec"])
def test_i9_summary_json_is_in_the_help(mod):
    assert "--summary-json" in mod.build_parser().format_help()
