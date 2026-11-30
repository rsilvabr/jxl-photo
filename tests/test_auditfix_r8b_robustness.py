#!/usr/bin/env python3
"""R8b of the 2026-11-30 audit fixes (2.31.1-dev12): paths, the tools' own
folders, small exit codes and messages, the decoder's grey thumbnail page.

  A-060  modes 6/7 with a RELATIVE input from inside the export folder found
         nothing (`-k relative_input_mode6`).
  A-066  a relative input + a name starting with '#', '-' or a space became an
         argfile comment / an option (`-k relative_odd_names`); P-17: the
         jxlphoto-src of a master is the same with a relative or an absolute
         input (`-k same_src`, a control).
  A-096  --icc_out=<long path> gets the \\\\?\\ prefix (`-k long_icc_out`).
  A-098  a folder whose name ends in a space or a dot is said (`-k unopenable`).
  A-058  modes 6/7: the recovered copies in EXPORT_JPEG_FOLDER of the overlay
         are left out file by file, never the folder by its name — a
         symmetric setup still archives (`-k a058`; the review's fix).
  A-082  the decoder skips the recompressor's renamed mode 1/3/5 folders
         (`-k recompressor_folders`).
  A-083  modes 1/3: a renamed CONVERT_OUTPUT_FOLDER is the decode's own
         (`-k convert_output_folder`).
  A-138  the transcoder's --workers 0 is a usage error, exit 2 (`-k workers_0`).
  P-37   the decoder's summary says the original TIFFs it refused, exit 0
         (`-k refused_originals`).
  A-150  a Ctrl+C in the planning leaves a line in the log (`-k interrupted`).
  R6-S5/S6  one conversion of the reduced pages to sRGB; a grey one keeps its
         values without a WARNING (`-k grey_thumbnail`).
  R8a-S6 the thumbnail box's temp is as long as its write path (`-k box_temp`).
  A-156  latent literals read the setting (`-k latent_literal`).

Real codecs and ExifTool, in folders named with Japanese, [ ], a space and
"100%off %d". Pre-fix proof: the whole base commit (v2.31.1-dev11) extracted,
this file copied into its tests/ folder.
"""

import json
import logging
import os
import shutil
import subprocess
import sys
import types
import uuid
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import jxl_photo_common as common  # noqa: E402
import jxl_jpeg_transcoder as tr  # noqa: E402
import jxl_recompressor as rec  # noqa: E402
import jxl_tiff_decoder as dec  # noqa: E402
import jxl_tiff_encoder as enc  # noqa: E402

real = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")
windows = pytest.mark.skipif(os.name != "nt", reason="Windows path rules")

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
X = "\\\\?\\"


# ----------------------------------------------------------------- helpers
def _env(tmp_path, **extra):
    for sub in ("logs", "appdata"):
        (tmp_path / sub).mkdir(exist_ok=True)
    env = {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
           "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"), "APPDATA": str(tmp_path / "appdata"),
           "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    env.update({k: str(v) for k, v in extra.items()})
    return env


def _script(tmp_path, name, *args, cwd=None, **env):
    r = subprocess.run([sys.executable, str(REPO / name), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=900, env=_env(tmp_path, **env), stdin=subprocess.DEVNULL,
                       cwd=None if cwd is None else str(cwd))
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _lib(tmp_path, *parts) -> Path:
    p = tmp_path / HOSTILE / "01_Z7"
    for x in parts:
        p = p / x
    p.mkdir(parents=True, exist_ok=True)
    return p


def _pixels(h=48, w=64, seed=3, channels=3) -> np.ndarray:
    """Gradient + grain, 16 bits (lesson L5)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    base = np.stack([xx * 700 + 6000, yy * 900 + 7000, (xx + yy) * 350 + 9000], axis=-1)
    a = (base + rng.integers(0, 400, base.shape)).clip(0, 65535).astype(np.uint16)
    return a[:, :, 0] if channels == 1 else a


def _tiff(path: Path, **kw) -> Path:
    tifffile.imwrite(str(path), _pixels(), photometric="rgb", metadata=None, **kw)
    return path


def _jpeg(path: Path) -> Path:
    from PIL import Image
    Image.fromarray((_pixels() >> 8).astype(np.uint8)).save(str(path), quality=92)
    return path


def _jxl(tmp_path, path: Path) -> Path:
    """A small lossy JXL from a PNG, made beside tmp_path and moved into the
    hostile folder."""
    from PIL import Image
    png = tmp_path / f"{uuid.uuid4().hex}.png"
    out = tmp_path / f"{uuid.uuid4().hex}.jxl"
    Image.fromarray((_pixels() >> 8).astype(np.uint8)).save(str(png))
    subprocess.run(["cjxl", str(png), str(out), "-d", "1", "-e", "1"], check=True,
                   capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
    shutil.move(str(out), str(path))
    return path


def _relation(tmp_path, path) -> list:
    af = tmp_path / f"{uuid.uuid4().hex}.args"
    af.write_text(f"-charset\nfilename=utf8\n-j\n-XMP-dc:Relation\n{path}\n", encoding="utf-8")
    r = subprocess.run(["exiftool", "-@", str(af)], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=120)
    rel = json.loads(r.stdout.decode("utf-8", "replace") or "[{}]")[0].get("Relation", [])
    return rel if isinstance(rel, list) else [rel]


class _Log:
    """A stand-in logger: the lines each level got."""

    def __init__(self):
        self.lines = {"info": [], "warning": [], "error": [], "debug": []}
        self.handlers = [object()]

    def __getattr__(self, level):
        if level in ("info", "warning", "error", "debug"):
            return lambda msg, *a, **k: self.lines[level].append(str(msg))
        raise AttributeError(level)


# ================================================== GROUP 1 — paths
# A-060: modes 6/7, a relative input from inside the export folder.
def _mode6_tree(tmp_path, kind):
    export = _lib(tmp_path, "_EXPORT")
    folder = export / "TIFF16 [a]"
    folder.mkdir()
    if kind == "tiff":
        _tiff(folder / "DSC_0001 写真.tif")
    elif kind == "jpeg":
        _jpeg(folder / "DSC_0001 写真.jpg")
    else:
        _jxl(tmp_path, folder / "DSC_0001 写真.jxl")
    return export


@real
@pytest.mark.parametrize("script, kind, out_folder", [
    ("jxl_tiff_encoder.py", "tiff", enc.EXPORT_JXL_FOLDER),
    ("jxl_tiff_decoder.py", "jxl", dec.EXPORT_TIFF_FOLDER),
    ("jxl_recompressor.py", "jxl", rec.EXPORT_JXL_FOLDER),
    ("jxl_jpeg_transcoder.py", "jpeg", tr.EXPORT_JXL_FOLDER),
], ids=["encoder", "decoder", "recompressor", "transcoder"])
def test_a060_relative_input_mode6_finds_the_files(tmp_path, script, kind, out_folder):
    export = _mode6_tree(tmp_path, kind)
    rc, log = _script(tmp_path, script, "TIFF16 [a]", "--mode", "6", "--workers", "1",
                      "--dry-run", cwd=export)
    assert rc == 0, log
    # the file's destination below the marker (on the base: no file found)
    assert str(export / out_folder) in _flat(log), log


# A-066: a relative input, names an argfile line or cjxl would misread.
ODD_NAMES = ("#hash 写真", "-dash 写真", " lead 写真")


@real
def test_a066_relative_odd_names_convert(tmp_path):
    src = _lib(tmp_path, "odd [x]")
    for n in ODD_NAMES:
        _tiff(src / f"{n}.tif")
    out = _lib(tmp_path, "out [x]")
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", ".", out, "--mode", "0",
                      "--distance", "0", "--workers", "1", cwd=src)
    assert rc == 0, log
    assert sorted(p.name for p in out.glob("*.jxl")) == sorted(f"{n}.jxl" for n in ODD_NAMES)
    # ... and back, the decoder given the JXL folder as '.' too.
    back = _lib(tmp_path, "back [x]")
    rc, log = _script(tmp_path, "jxl_tiff_decoder.py", ".", back, "--mode", "0",
                      "--workers", "1", "--no-preview", cwd=out)
    assert rc == 0, log
    assert sorted(p.name for p in back.glob("*.tif")) == sorted(f"{n}.tif" for n in ODD_NAMES)


@real
def test_p17_same_src_with_a_relative_or_an_absolute_input(tmp_path):
    """Control (passes on the base too): the location id was always made from
    the absolute path, so making the input absolute changes no mark."""
    src = _lib(tmp_path, "src [x]")
    tif = _tiff(src / "DSC_0002 (2) 写真.tif")
    out_rel, out_abs = _lib(tmp_path, "rel [x]"), _lib(tmp_path, "abs [x]")
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", "src [x]", out_rel, "--mode", "0",
                      "--distance", "0", "--workers", "1", cwd=src.parent)
    assert rc == 0, log
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", src, out_abs, "--mode", "0",
                      "--distance", "0", "--workers", "1")
    assert rc == 0, log
    want = enc.SRC_PREFIX + common._source_path_id(tif)
    for out in (out_rel, out_abs):
        rel = [str(t) for t in _relation(tmp_path, out / (tif.stem + ".jxl"))]
        assert want in rel, rel


def test_a066_absolute_io_unit():
    ns = types.SimpleNamespace(input=Path("a [x] 写真"), output="out [x]")
    common._absolute_io(ns)
    assert ns.input == Path(os.path.abspath("a [x] 写真")) and isinstance(ns.input, Path)
    assert ns.output == os.path.abspath("out [x]") and isinstance(ns.output, str)
    ns = types.SimpleNamespace(input=None, output=None)
    common._absolute_io(ns)
    assert ns.input is None and ns.output is None


def test_a060_relative_root_anchors_on_the_closest_marker(tmp_path, monkeypatch):
    """A library under 'Lightroom_Export' (it matches '_EXPORT' too, #601):
    with the root given relative, the base compared a relative root with
    absolute parts, took the run for one not under its root and anchored on
    the FIRST match from the top."""
    export = tmp_path / "Lightroom_Export" / HOSTILE / "01_Z7" / "_EXPORT"
    (export / "TIFF16 [a]").mkdir(parents=True)
    monkeypatch.chdir(export)
    m = enc.EXPORT_MARKER.lower()
    parts = list(Path(os.path.abspath("TIFF16 [a]")).parts)
    idx = common._marker_anchor_index(parts, Path("TIFF16 [a]"), m)
    assert idx is not None and parts[idx] == "_EXPORT", parts[idx] if idx is not None else idx
    # Parts given relative: searched as absolute, the index into what was
    # passed; a marker above them is None for such a caller.
    assert common._marker_anchor_index(["TIFF16 [a]"], Path("TIFF16 [a]"), m) is None
    monkeypatch.chdir(export.parent)
    assert common._marker_anchor_index(["_EXPORT", "TIFF16 [a]"], Path("_EXPORT"), m) == 0


# A-096: the value of --icc_out=<path>.
def test_a096_long_icc_out_gets_the_prefix():
    long = "C:\\" + "\\".join(["吾妻山 [x] 100%off %d " + "a" * 40] * 5) + "\\djxl_out.icc"
    assert len(long) > 240
    out = common._long_codec_paths(["djxl", "in.jxl", "-", "--icc_out=" + long,
                                    "--orig_icc_out=" + long, "--num_threads=4"])
    assert out[3] == "--icc_out=" + X + long and out[4] == "--orig_icc_out=" + X + long
    assert out[5] == "--num_threads=4"
    # never for ImageMagick, never a short or a relative value
    assert common._long_codec_paths(["magick", "--x=" + long]) == ["magick", "--x=" + long]
    short = "C:\\temp\\x.icc"
    assert common._long_codec_paths(["djxl", "--icc_out=" + short])[1] == "--icc_out=" + short
    rel = "a" * 260 + ".icc"
    assert common._long_codec_paths(["djxl", "--icc_out=" + rel])[1] == "--icc_out=" + rel


@real
@windows
def test_a096_long_icc_out_decode_with_a_long_temp(tmp_path):
    """A temp folder of ~240 characters (TMP/TEMP, as another program may hand
    one): every decode that asked djxl for the profile failed."""
    from PIL import ImageCms
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    src = _lib(tmp_path, "src [x]")
    _tiff(src / "DSC_0003 (2).tif", iccprofile=srgb)
    jxl = _lib(tmp_path, "jxl [x]")
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", src, jxl, "--mode", "0",
                      "--distance", "1", "--workers", "1")
    assert rc == 0, log
    deep = tmp_path / "t 吾妻山 [x]"
    while len(str(deep)) < 236:
        deep = deep / ("d" * min(30, 239 - len(str(deep))))
    try:
        os.makedirs(str(deep), exist_ok=True)
    except OSError as e:
        pytest.skip(f"no long paths here: {e}")
    assert 230 <= len(str(deep)) < 250
    back = _lib(tmp_path, "back [x]")
    rc, log = _script(tmp_path, "jxl_tiff_decoder.py", jxl, back, "--mode", "0", "--workers",
                      "1", "--no-preview", TMP=deep, TEMP=deep)
    assert rc == 0, log
    assert (back / "DSC_0003 (2).tif").exists(), log


# A-098: names that end in a space or a dot.
def _odd_tree(tmp_path):
    root = _lib(tmp_path, "odd names [x]")
    shutil.copyfile(str(_tiff(tmp_path / "plain.tif")), str(root / "normal 写真.tif"))
    made = []
    for folder in ("末尾スペース [x] ", "末尾ドット."):
        target = X + str(root / folder)
        try:
            os.mkdir(target)
            shutil.copyfile(str(tmp_path / "plain.tif"), target + "\\a.tif")
        except OSError as e:
            pytest.skip(f"cannot make {folder!r}: {e}")
        made.append(target)
    return root, made


def _rm_odd(made):
    for target in made:
        shutil.rmtree(target, ignore_errors=True)


@windows
def test_a098_unopenable_folder_names_are_said_once(tmp_path, monkeypatch):
    root, made = _odd_tree(tmp_path)
    try:
        log = _Log()
        monkeypatch.setattr(enc, "logger", log)
        enc._UNOPENABLE_NAMES_SAID.clear()
        enc.find_tiffs_recursive(root)
        enc.find_tiffs_recursive(root)          # a second walk of the run: said once
        said = [ln for ln in log.lines["warning"] if "ends in a space or a dot" in ln]
        assert len(said) == 1, log.lines
        named = " ".join(log.lines["warning"])
        assert "末尾スペース [x] " in named and "末尾ドット." in named
        # The transcoder's walks (an auto run walks for JPEGs, PNGs and JXLs).
        tlog = _Log()
        monkeypatch.setattr(tr, "logger", tlog)
        tr._UNOPENABLE_NAMES_SAID.clear()
        tr.find_jpegs_recursive(root)
        tr.find_pngs_recursive(root)
        assert sum("ends in a space or a dot" in ln for ln in tlog.lines["warning"]) == 1
        # The decoder's and the recompressor's (the common walk).
        dlog = _Log()
        monkeypatch.setattr(dec, "logger", dlog)
        dec._UNOPENABLE_NAMES_SAID.clear()
        dec.find_jxls_recursive(root)
        assert any("ends in a space or a dot" in ln for ln in dlog.lines["warning"])
    finally:
        _rm_odd(made)


@real
@windows
def test_a098_unopenable_folder_warning_in_a_run(tmp_path):
    root, made = _odd_tree(tmp_path)
    try:
        rc, log = _script(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "1",
                          "--workers", "1", "--dry-run")
        assert rc == 0, log
        assert "ends in a space or a dot" in _flat(log), log
    finally:
        _rm_odd(made)


def test_a098_a_plain_tree_says_nothing(tmp_path, monkeypatch):
    root = _lib(tmp_path, "plain [x]")
    _tiff(root / "a 写真.tif")
    log = _Log()
    monkeypatch.setattr(enc, "logger", log)
    enc.find_tiffs_recursive(root)
    assert not any("space or a dot" in ln for ln in log.lines["warning"])


# ================================================== GROUP 2 — own folders
def _overlay(tmp_path, data) -> Path:
    p = tmp_path / "overlay 写真 [x].json"
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


@real
def test_a058_auto_mode6_export_jpeg_folder_from_the_overlay(tmp_path):
    """Auto mode 6, three runs, EXPORT_JPEG_FOLDER renamed in the overlay: on
    the base the third run saw run 2's recovered JPEGs and the originals map
    onto one JXL, exit 2 on every run."""
    ov = _overlay(tmp_path, {"jxl_jpeg_transcoder": {"EXPORT_JPEG_FOLDER": "JPEG_back 写真"}})
    jpg = _lib(tmp_path, "_EXPORT", "JPG")
    for n in ("DSC_0001 (2).jpg", "DSC_0002 [b].jpg"):
        _jpeg(jpg / n)
    for i in (1, 2, 3):
        rc, log = _script(tmp_path, "jxl_jpeg_transcoder.py", jpg.parent.parent, "--mode", "6",
                          "--workers", "1", JXLPHOTO_SETTINGS=ov)
        assert rc == 0, (i, log)
    assert sorted(p.name for p in (jpg.parent / "JPEG_back 写真").glob("*.jpg")) == [
        "DSC_0001 (2).jpg", "DSC_0002 [b].jpg"]


@real
@pytest.mark.parametrize("mode", ["6", "7"])
def test_a058_symmetric_setup_still_archives(tmp_path, mode):
    """The review of R8b (a guard: it passes on v2.31.1-dev11 and failed on
    the round's first fix): EXPORT_JPEG_FOLDER = the user's own JPEG folder —
    a recovery lands back on the originals. Skipped by its name, nothing was
    archived, exit 0 (the rc7 second review's R2, in modes 6/7 this time)."""
    section = {"EXPORT_JPEG_FOLDER": "JPG 写真"}
    if mode == "7":
        section["EXPORT_JPEG_SUBFOLDER"] = "JPG 写真"
    ov = _overlay(tmp_path, {"jxl_jpeg_transcoder": section})
    jpg = _lib(tmp_path, "_EXPORT", "JPG 写真")
    for n in ("DSC_0001 (2).jpg", "DSC_0002 [b].jpg"):
        _jpeg(jpg / n)
    archive = jpg.parent / tr.EXPORT_JXL_FOLDER
    for i in (1, 2, 3):
        if i == 3:
            _jpeg(jpg / "DSC_0003 new.jpg")
        rc, log = _script(tmp_path, "jxl_jpeg_transcoder.py", jpg.parent.parent, "--mode", mode,
                          "--workers", "1", JXLPHOTO_SETTINGS=ov)
        assert rc == 0, (i, log)
        want = ["DSC_0001 (2).jxl", "DSC_0002 [b].jxl"] + (["DSC_0003 new.jxl"] if i == 3 else [])
        assert sorted(p.name for p in archive.glob("*.jxl")) == want, (i, log)
    assert sorted(p.name for p in jpg.glob("*.jpg")) == [
        "DSC_0001 (2).jpg", "DSC_0002 [b].jpg", "DSC_0003 new.jpg"]


def test_a058_export_jpeg_folder_names_unit(monkeypatch):
    """The setting's name is never a folder skipped whole (R2): the flag's
    is, and the setting's folder is judged file by file in modes 6/7."""
    monkeypatch.setattr(tr, "EXPORT_JPEG_FOLDER", "JPEG_back 写真")
    monkeypatch.setattr(tr, "EXPORT_JPEG_SUBFOLDER", "")
    ns = types.SimpleNamespace
    for mode in (0, 1, 2, 4, 5, 6, 7, 8):
        args = ns(mode=mode, export_jpeg_folder=None, output_name=None, export_subfolder=None)
        names = tr._decode_output_folder_names(args)
        assert "jpeg_back 写真" not in names, mode
        assert tr._recovered_folder_by_setting(args, names) == (
            "jpeg_back 写真" if mode in (6, 7) else None), mode
    # the run's flag: skipped by its name, as before, and nothing judged per file
    args = ns(mode=7, export_jpeg_folder="flag [x]", export_subfolder=None)
    names = tr._decode_output_folder_names(args)
    assert "flag [x]" in names and "jpeg_back 写真" not in names
    assert tr._recovered_folder_by_setting(args, names) is None
    # mode 7 with an input subfolder (flag or setting): only its files are sources
    args = ns(mode=7, export_jpeg_folder=None, export_subfolder="JPG")
    assert tr._recovered_folder_by_setting(args, tr._decode_output_folder_names(args)) is None
    monkeypatch.setattr(tr, "EXPORT_JPEG_SUBFOLDER", "JPG")
    args = ns(mode=7, export_jpeg_folder=None, export_subfolder=None)
    assert tr._recovered_folder_by_setting(args, tr._decode_output_folder_names(args)) is None
    assert tr._recovered_folder_by_setting(ns(mode=7, export_jpeg_folder=None, export_subfolder=""),
                                           frozenset()) == "jpeg_back 写真"
    # a shipped name is skipped by its name already
    monkeypatch.setattr(tr, "EXPORT_JPEG_FOLDER", "JPEG_recovered")
    args = ns(mode=6, export_jpeg_folder=None, export_subfolder=None)
    assert tr._recovered_folder_by_setting(args, tr._decode_output_folder_names(args)) is None


def test_a058_only_the_recovered_twins_are_left_out(tmp_path, monkeypatch):
    """A file of the setting's folder is a candidate only when another source
    of the run makes the same JXL; alone, it is the user's own. (Since
    2.31.1-dev13 a candidate goes only when proven by its content:
    tests/test_auditfix_r8c_recovered_twins.py.)"""
    monkeypatch.setattr(tr, "EXPORT_JPEG_FOLDER", "JPEG_back 写真")
    lib = _lib(tmp_path)
    export = lib / "_EXPORT"
    files = [export / "JPG [a]" / "DSC_0001 (2).jpg",            # an original
             export / "JPEG_back 写真" / "DSC_0001 (2).jpg",      # its recovered copy
             export / "JPEG_back 写真" / "DSC_0009 alone.jpg",    # no twin: the user's
             export / "JPG [a]" / "sub" / "DSC_0002.jpeg",
             export / "jpeg_BACK 写真" / "sub" / "DSC_0002.jpg",  # twin by stem, any case
             export / "JPG [a]" / "JPEG_back 写真" / "DSC_0003.jpg",   # deeper: never judged
             export / "DSC_0004.jpg",                            # directly below the marker
             export / "JPEG_back 写真" / "DSC_0004.jpg",
             lib / "outside" / "DSC_0001 (2).jpg"]               # no marker: no source
    found = tr._recovered_twin_candidates(files, lib, "jpeg_back 写真")
    assert found == {files[1]: [files[0]], files[4]: [files[3]], files[7]: [files[6]]}
    # all of them in the setting's folder (the symmetric setup): none goes
    own = [f for f in files if f.parent.name == "JPEG_back 写真" and f.parent.parent == export]
    assert tr._recovered_twin_candidates(own, lib, "jpeg_back 写真") == {}


def test_a083_convert_output_folder_by_its_setting(monkeypatch):
    monkeypatch.setattr(tr, "CONVERT_OUTPUT_FOLDER", "conv 写真 [x]")
    # argparse's --output-name default is the setting itself
    for mode in (1, 3):
        names = tr._decode_output_folder_names(
            types.SimpleNamespace(mode=mode, output_name="conv 写真 [x]"))
        assert "conv 写真 [x]" in names, mode
    names = tr._decode_output_folder_names(
        types.SimpleNamespace(mode=6, output_name="conv 写真 [x]", export_jpeg_folder=None))
    assert "conv 写真 [x]" not in names


def test_a082_recompressor_folders_renamed_in_the_overlay(tmp_path, monkeypatch):
    ov = _overlay(tmp_path, {"jxl_recompressor": {"CONVERTED_JXL_FOLDER": "rec out 写真",
                                                  "JXL_FOLDER_NAME": "rec sib [x]"}})
    monkeypatch.setenv("JXLPHOTO_SETTINGS", str(ov))
    monkeypatch.setattr(dec, "_other_tool_folders_cache", None)
    names = dec._other_tool_output_folders()[0]
    assert "rec out 写真" in names and "rec sib [x]" in names
    # the finder: the recompressor's copy below the master is not a master
    masters = _lib(tmp_path, "_EXPORT", enc.EXPORT_JXL_FOLDER)
    (masters / "rec out 写真").mkdir()
    (masters / "DSC_0001 (2).jxl").write_bytes(b"\x00\x00\x00\x0cJXL \r\n\x87\n")
    (masters / "rec out 写真" / "DSC_0001 (2).jxl").write_bytes(b"\x00\x00\x00\x0cJXL \r\n\x87\n")
    found = dec.find_jxls_mode6(masters.parent.parent)
    assert [p.parent.name for p in found] == [enc.EXPORT_JXL_FOLDER], found


# ================================================== GROUP 3 — exit codes, messages
def test_a138_transcoder_workers_0_is_a_usage_error(tmp_path):
    src = _lib(tmp_path, "w0 [x]")
    _jpeg(src / "a 写真.jpg")
    rc, log = _script(tmp_path, "jxl_jpeg_transcoder.py", src, "--workers", "0")
    assert rc == 2, log
    assert "usage:" in log and "--workers must be >= 1" in log


@real
def test_p37_refused_originals_in_the_summary(tmp_path):
    src = _lib(tmp_path, "src [x]")
    for n in ("DSC_0001 (2)", "DSC_0002 [b]"):
        _tiff(src / f"{n}.tif")
    jxl = _lib(tmp_path, "jxl [x]")
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", src, jxl, "--mode", "0",
                      "--distance", "0", "--workers", "1")
    assert rc == 0, log
    dest = _lib(tmp_path, "dest [x]")
    for n in ("DSC_0001 (2)", "DSC_0002 [b]"):
        shutil.copy2(str(src / f"{n}.tif"), str(dest / f"{n}.tif"))     # originals
    rc, log = _script(tmp_path, "jxl_tiff_decoder.py", jxl, dest, "--mode", "0",
                      "--workers", "1", "--no-preview")
    assert rc == 0, log
    assert "Refused (2): original TIFFs without this tool's marker" in _flat(log), log


def test_p37_original_tiffs_among_reads_the_marks(monkeypatch):
    monkeypatch.setattr(dec, "_read_source_markers_batch", lambda paths: {
        "a.tif": {"src": None, "srcsum": None},
        "b.tif": {"src": "1234", "srcsum": None},
        "c.tif": {"src": None, "srcsum": None, "unread": True}})
    assert dec._original_tiffs_among(["a.tif", "b.tif", "c.tif"]) == ["a.tif"]
    assert dec._original_tiffs_among([]) == []


def test_a150_interrupted_exit_says_the_planning():
    g = types.SimpleNamespace(logger=_Log(), _ctrl_c_seen=False)
    assert common._interrupted_exit(g) == 130
    assert g.logger.lines["warning"] == ["Interrupted (Ctrl+C) outside the conversion (planning or the end-of-run steps)"]
    # a run the #702 handler finished said it already
    g = types.SimpleNamespace(logger=_Log(), _ctrl_c_seen=True)
    assert common._interrupted_exit(g) == 130 and not g.logger.lines["warning"]
    # no log yet (setup_logger has not run): nothing on stderr
    lg = _Log()
    lg.handlers = []
    g = types.SimpleNamespace(logger=lg, _ctrl_c_seen=False)
    assert common._interrupted_exit(g) == 130 and not lg.lines["warning"]


def test_a150_every_backend_main_and_serve_say_it():
    import ast
    import inspect
    for mod in (enc, dec, tr, rec):
        src = Path(mod.__file__).read_text(encoding="utf-8")
        tail = src[src.index('if __name__ == "__main__":'):]
        assert "_common._interrupted_exit(_G)" in tail, mod.__name__
        assert "sys.exit(130)" not in tail, mod.__name__
    serve = inspect.getsource(common._serve)
    assert "_interrupted_exit" in serve and "return 130" not in serve


# ================================================== GROUP 5 — decoder thumbnails
@pytest.mark.parametrize("mode", ["L", "RGB"])
def test_grey_thumbnail_reduction_unit(mode):
    from PIL import Image, ImageCms
    sys.path.insert(0, str(REPO / "tests"))
    from _icc_fixtures import grey_toe_icc
    img = Image.new(mode, (16, 12), 90 if mode == "L" else (200, 40, 30))
    icc = grey_toe_icc() if mode == "L" else ImageCms.ImageCmsProfile(
        ImageCms.createProfile("sRGB")).tobytes()
    out, err = dec._reduction_to_srgb(img, icc)
    assert err is None
    if mode == "L":
        assert out is img                      # a grey page keeps its values
    assert dec._reduction_to_srgb(img, None) == (img, None)


@real
def test_grey_thumbnail_page_rebuilt_without_a_warning(tmp_path):
    """A grey Capture One export with a GRAY profile and its thumbnail page:
    on the base every decode said "its conversion to sRGB failed"."""
    sys.path.insert(0, str(REPO / "tests"))
    from _icc_fixtures import grey_toe_icc
    src = _lib(tmp_path, "grey [x]")
    tif = src / "DSC_0040 (2).tif"
    with tifffile.TiffWriter(str(tif)) as w:
        w.write(_pixels(300, 400, channels=1), photometric="minisblack", metadata=None,
                iccprofile=grey_toe_icc(), software="Capture One Windows")
        w.write((_pixels(120, 160, seed=4, channels=1) >> 8).astype(np.uint8),
                photometric="minisblack", metadata=None, subfiletype=1, software="")
    jxl = _lib(tmp_path, "jxl [x]")
    rc, log = _script(tmp_path, "jxl_tiff_encoder.py", src, jxl, "--mode", "0",
                      "--distance", "0", "--workers", "1")
    assert rc == 0, log
    back = _lib(tmp_path, "back [x]")
    rc, log = _script(tmp_path, "jxl_tiff_decoder.py", jxl, back, "--mode", "0",
                      "--workers", "1", "--no-preview")
    assert rc == 0, log
    logs = log + "".join(p.read_text(encoding="utf-8", errors="replace")
                         for p in (tmp_path / "logs").rglob("*.log"))
    assert "conversion to sRGB failed" not in logs, logs[-3000:]
    with tifffile.TiffFile(str(back / tif.name)) as t:
        pages = [(p.shape, int(p.subfiletype)) for p in t.pages]
    assert pages == [((300, 400), 0), ((120, 160), 1)], pages


# ================================================== R8a review S6 — box temp
def test_box_temp_of_a_thumbnail_rewrite_is_as_long(tmp_path):
    folder = _lib(tmp_path, "box [x]")
    write_path = folder / f"{uuid.uuid4().hex}_DSC_0001 (2).jxl.tmp"
    tmp = common._box_temp_path(write_path)
    assert len(str(tmp)) == len(str(write_path)) and tmp != write_path
    assert tmp.parent == folder and tmp.name.endswith("_DSC_0001 (2).jxl.tmp")
    plain = folder / "DSC_0001 (2).jxl"
    assert common._box_temp_path(plain).name.endswith("_DSC_0001 (2).jxl.tmp")


# ================================================== A-156 — latent literals
def test_latent_literal_effort_and_distance_read_the_settings(monkeypatch):
    import inspect
    sig = inspect.signature(tr.process_group_transcode)
    assert sig.parameters["effort"].default is None
    import jxl_photo as wp
    monkeypatch.setattr(enc, "CJXL_DISTANCE", 0.3)
    assert wp._sane_distance("garbage") == 0.3
    assert wp._sane_distance("garbage", fallback=0.05) == 0.05
    assert inspect.signature(wp._mode_title).parameters["marker"].default is None
    assert wp._mode_title(6) == f"Marker {wp.ToolConfig.export_marker} (full)"
