"""Round 122 (v2.31.1-dev23): counters and fail-open leftovers (U-27, U-31,
U-33, U-34 of the cross-review plan 261207).

- U-27: a page/file reported written whose STAGED file is gone when its
  folder leaves staging was a `KEEP (staging file missing)` WARNING counted
  as success ("0 errors", exit 0, nothing in the folder). It is an ERROR now
  in the encoder, the decoder and both transcoder movers: the summary, the
  `##JXLSUM##` line and the exit code say so.
- U-31: every path that decides to overwrite or delete asks `_path_state`
  (common): "absent" only for a path that is not there; a path that cannot
  be looked at is "unreadable" -- the file's error or a KEEP, never "absent"
  (os.path.exists said False on ANY error: the decoder's swap check read an
  unreadable TIFF as "still absent"). A source whose identity could not be
  recorded is "changed" at the swap.
- U-33: the transcoder's `--icc-profile <file>` goes to ImageMagick as a copy
  with a fixed name in the file's temp folder (ImageMagick globs `[ ]` in an
  input name: `Printer [v2].icc` opened `Printer 2.icc`).
- U-34: the wizard's setup download and settings reset never replace nor
  delete a file they did not create (`.bak`, `.bak2`, ...; temp names of
  their own).
- U-30 (the owner's D-7 of 2026-12-09, "more margin"): the PSNR floor of a
  lossy round trip goes by the master's distance -- 32 dB up to d=0.1, 25 up
  to 0.25, 22 up to 0.5, 20 up to 1.0 and above (_LOSSY_PSNR_FLOORS, one
  table in common, never below VERIFY_LOSSY_MIN_PSNR); the encoder's and the
  recompressor's checks read it. Before: 20 dB at every distance.

REAL cjxl, djxl and exiftool, in hostile folders (Japanese, `[ ]`, a space,
`%`) -- one of them past 260 characters.
"""
import ast
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
HOSTILE = "写真 [r122] 100%off %d (2)"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
needs_magick = pytest.mark.skipif(not shutil.which("magick"), reason="needs ImageMagick")

BACKENDS = ("jxl_tiff_encoder.py", "jxl_tiff_decoder.py", "jxl_jpeg_transcoder.py",
            "jxl_recompressor.py")

_MODS = {}


def _mod(script):
    if script not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(
                "r122_" + Path(script).stem, str(SCRIPTS / script))
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS[script] = m
    return _MODS[script]


# The runner a test starts as a subprocess: it loads a backend from SCRIPTS,
# installs ONE fault and runs main() with the rest of the command line.
#   unlink         -- the worker's staged output is removed right after it
#                     reports success (another program took it);
#   deny:<path>    -- os.stat/os.lstat of that path raise PermissionError
#                     (a file that cannot be looked at).
_RUNNER = r'''
import importlib.util, os, sys
from pathlib import Path
script, fault = sys.argv[1], sys.argv[2]
sys.argv = [script] + sys.argv[3:]
sys.path.insert(0, str(Path(script).parent))
stem = Path(script).stem
spec = importlib.util.spec_from_file_location(stem, script)
m = importlib.util.module_from_spec(spec)
sys.modules[stem] = m
spec.loader.exec_module(m)
kind, _, name = fault.partition(":")
if kind == "deny":
    def _deny(real):
        def inner(p, *a, **k):
            try:
                same = (os.path.normcase(os.path.abspath(os.fspath(p)))
                        == os.path.normcase(os.path.abspath(name)))
            except (TypeError, ValueError):
                same = False
            if same:
                raise PermissionError(13, "Access is denied (test)", os.fspath(p))
            return real(p, *a, **k)
        return inner
    os.stat, os.lstat = _deny(os.stat), _deny(os.lstat)
elif kind == "unlink":
    worker, at = {"jxl_tiff_encoder": ("convert_one", 1),
                  "jxl_tiff_decoder": ("convert_multipage_jxl_group", 2),
                  "jxl_jpeg_transcoder": ("encode_one_transcode", 1)}[stem]
    real = getattr(m, worker)
    def wrapped(*a, **k):
        r = real(*a, **k)
        if r[1] in ("ok", "overwrite", "reconvert"):
            Path(a[at]).unlink()
        return r
    setattr(m, worker, wrapped)
try:
    m.main()
except SystemExit as e:
    raise SystemExit(e.code)
'''


def _run(tmp, script, fault, *args, timeout=600):
    runner = tmp / "runner.py"
    runner.write_text(_RUNNER, encoding="utf-8")
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "",
           "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
           "APPDATA": str(tmp / "appdata")}
    (tmp / "appdata").mkdir(exist_ok=True)
    r = subprocess.run([sys.executable, str(runner), str(SCRIPTS / script), fault,
                        *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _summary(out):
    lines = [ln for ln in out.splitlines() if ln.startswith("##JXLSUM## ")]
    assert lines, out[-3000:]
    return json.loads(lines[-1][len("##JXLSUM## "):])


def _tiff(path, seed=1, w=96, h=64):
    import tifffile
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    tifffile.imwrite(str(path), (rng.random((h, w, 3)) * 65535).astype(np.uint16),
                     photometric="rgb")
    return path


def _jpeg(path, seed=1, w=96, h=64):
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    Image.fromarray((rng.random((h, w, 3)) * 255).astype(np.uint8)).save(path, quality=90)
    return path


def _files(folder, suffix):
    return sorted(p for p in Path(folder).rglob("*") if p.suffix.lower() == suffix)


# ------------------------------------------------------------------ U-27

@needs_tools
@pytest.mark.parametrize("long_path", [False, True], ids=["short", "past260"])
@pytest.mark.parametrize("script", ["jxl_tiff_encoder.py", "jxl_tiff_decoder.py",
                                    "jxl_jpeg_transcoder.py"])
def test_u27_a_staged_file_gone_before_its_move_is_an_error(tmp_path, script, long_path):
    root = tmp_path / HOSTILE
    if long_path:
        # The source and output folders past 260 characters (the codecs get
        # the long-path prefix, #541).
        root = root / ("長い [道] " * 12).strip() / ("deep %d (x) " * 10).strip()
        assert len(str(root / "out" / "a [1].jxl")) > 260
    src = root / "in"
    staging = tmp_path / "stg [x] 写真"
    staging.mkdir()
    if script == "jxl_jpeg_transcoder.py":
        _jpeg(src / "a [1].jpg")
        _jpeg(src / "b.jpg", seed=2)
        args = [src, "--mode", "0", "--force-transcode"]
    elif script == "jxl_tiff_encoder.py":
        _tiff(src / "a [1].tif")
        _tiff(src / "b.tif", seed=2)
        args = [src, "--mode", "0", "--distance", "0"]
    else:
        tifs = root / "tifs"
        _tiff(tifs / "a [1].tif")
        _tiff(tifs / "b.tif", seed=2)
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", "none", tifs, src, "--mode", "0",
                       "--distance", "0", "--workers", "1")
        assert rc == 0, out[-3000:]
        args = [src, root / "out", "--mode", "0"]
    rc, out = _run(tmp_path, script, "unlink", *args, "--staging", staging,
                   "--workers", "1", "--summary-json")
    s = _summary(out)
    assert rc != 0, out[-3000:]
    assert s["errors"] == 2 and s["ok"] == 0, s
    assert "STAGING FILE MISSING" in out
    assert "KEEP (staging file missing)" not in out
    assert all("STAGING FILE MISSING" in f["reason"] for f in s["failures"]), s["failures"]


# ------------------------------------------------------------------ U-31

def test_u31_path_state_absent_present_unreadable(tmp_path, monkeypatch):
    c = _mod("jxl_tiff_encoder.py")._common
    there = tmp_path / HOSTILE / "x [1].jxl"
    there.parent.mkdir()
    there.write_bytes(b"x")
    assert c._path_state(there) == c.PATH_PRESENT
    assert c._path_state(there.parent / "nope.jxl") == c.PATH_ABSENT
    assert c._path_state(there / "below") == c.PATH_ABSENT          # a file as a folder
    real = os.stat

    def deny(p, *a, **k):
        if os.path.basename(os.fspath(p)) == there.name:
            raise PermissionError(13, "denied", os.fspath(p))
        return real(p, *a, **k)
    monkeypatch.setattr(os, "stat", deny)
    assert c._path_state(there) == c.PATH_UNREADABLE
    assert c._path_state("bad\x00name") in (c.PATH_UNREADABLE, c.PATH_ABSENT)


def test_u31_a_source_whose_identity_could_not_be_recorded_is_changed(tmp_path,
                                                                      monkeypatch):
    enc = _mod("jxl_tiff_encoder.py")
    src = tmp_path / HOSTILE / "s.tif"
    src.parent.mkdir()
    src.write_bytes(b"x")
    real = os.stat
    monkeypatch.setattr(os, "stat", lambda p, *a, **k: (_ for _ in ()).throw(
        PermissionError(13, "denied")) if os.fspath(p) == str(src) else real(p, *a, **k))
    monkeypatch.setattr(enc, "_source_identity", {})
    enc._record_source_identity(src)
    monkeypatch.setattr(os, "stat", real)
    assert enc._source_changed_since_read(src) is True
    # Never recorded: not checked (a direct caller, as before).
    assert enc._source_changed_since_read(tmp_path / "other.tif") is False


def test_u31_the_decoder_judged_absent_then_unreadable_is_changed(tmp_path, monkeypatch):
    dec = _mod("jxl_tiff_decoder.py")
    out = tmp_path / HOSTILE / "o.tif"
    out.parent.mkdir()
    monkeypatch.setattr(dec, "_judged_outputs", {os.path.normcase(str(out)): None})
    assert dec._output_changed_since_judged(out) is False       # still absent
    out.write_bytes(b"x")
    real = os.stat
    monkeypatch.setattr(os, "stat", lambda p, *a, **k: (_ for _ in ()).throw(
        PermissionError(13, "denied")) if os.fspath(p) == str(out) else real(p, *a, **k))
    monkeypatch.setattr(os.path, "exists", lambda p: False)     # what it used to say
    assert dec._output_changed_since_judged(out) is True
    assert dec._would_overwrite_group([], out) is True
    assert dec._would_skip_group([], out) is False


def test_u31_the_transcoder_processes_an_unreadable_output_and_errors(tmp_path,
                                                                     monkeypatch):
    tr = _mod("jxl_jpeg_transcoder.py")
    src = tmp_path / HOSTILE / "a.jpg"
    out = src.with_suffix(".jxl")
    src.parent.mkdir()
    src.write_bytes(b"x")
    out.write_bytes(b"y")
    real = os.stat
    monkeypatch.setattr(os, "stat", lambda p, *a, **k: (_ for _ in ()).throw(
        PermissionError(13, "denied")) if os.fspath(p) == str(out) else real(p, *a, **k))
    assert tr.should_process(src, out, smart=False, reconvert_val=False) is True
    tr.setup_logger()
    ow, err = tr._existing_output_or_error(src, out)
    assert ow is None and err[1] == "error" and "cannot be looked at" in err[2]


@needs_tools
@pytest.mark.parametrize("script", ["jxl_tiff_encoder.py", "jxl_jpeg_transcoder.py",
                                    "jxl_recompressor.py", "jxl_tiff_decoder.py"])
def test_u31_an_existing_output_that_cannot_be_looked_at_is_the_file_s_error(tmp_path,
                                                                             script):
    """The run neither writes over it nor reports success: exit 1, the
    existing file's bytes unchanged, no traceback."""
    root = tmp_path / HOSTILE
    src = root / "in"
    out_dir = root / "out"
    if script == "jxl_jpeg_transcoder.py":
        _jpeg(src / "a [1].jpg")
        args = [src, out_dir, "--mode", "0", "--force-transcode"]
        existing = out_dir / "a [1].jxl"
    elif script == "jxl_tiff_encoder.py":
        _tiff(src / "a [1].tif")
        args = [src, out_dir, "--mode", "0", "--distance", "0", "--overwrite"]
        existing = out_dir / "a [1].jxl"
    else:
        tifs = root / "tifs"
        _tiff(tifs / "a [1].tif")
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", "none", tifs, src, "--mode", "0",
                       "--distance", "0", "--workers", "1")
        assert rc == 0, out[-3000:]
        if script == "jxl_recompressor.py":
            args = [src, out_dir, "--mode", "0", "--distance", "0.5", "--overwrite"]
            existing = out_dir / "a [1].jxl"
        else:
            args = [src, out_dir, "--mode", "0", "--overwrite"]
            existing = out_dir / "a [1].tif"
    existing.parent.mkdir(parents=True, exist_ok=True)
    existing.write_bytes(b"not to be touched")
    rc, out = _run(tmp_path, script, f"deny:{existing}", *args, "--workers", "1")
    assert "Traceback" not in out, out[-4000:]
    assert rc == 1, out[-4000:]
    if script == "jxl_jpeg_transcoder.py":
        # The lossless route's planning guard reads the file's boxes first
        # (open() is not refused by this fault) and refuses it: the same
        # outcome, no write and exit 1; the worker's own check is pinned by
        # test_u31_the_transcoder_processes_an_unreadable_output_and_errors.
        assert "cannot be looked at" in out or "refused" in out, out[-4000:]
    else:
        assert "cannot be looked at" in out, out[-4000:]
    assert existing.read_bytes() == b"not to be touched"


# Every function that decides to overwrite or delete asks _path_state: none
# of them may call .exists()/os.path.exists/lexists (each says False for a
# path it cannot see). A temp file of the run itself is removed with
# unlink(missing_ok=True).
_DECIDERS = {
    "jxl_tiff_encoder.py": ("_would_skip", "convert_one", "_set_failed_output_aside",
                            "_move_dest_from_staging", "_delete_checked_sources",
                            "_clean_stale_split_pages", "_thumbnail_sync_guard",
                            "_mark_sync_same_bytes", "process_group",
                            "_tag_box_keep_reason", "_restamp_moved",
                            "_refuse_decodes_over_master", "_decode_over_master_why",
                            "_guard_existing_outputs"),
    "jxl_tiff_decoder.py": ("_output_changed_since_judged", "_would_overwrite_group",
                            "_would_skip_group", "convert_multipage_jxl_group",
                            "_move_dest_from_staging", "_delete_decoded_sources",
                            "process_group", "_tag_box_not_in_tiff", "_tagbox_why",
                            "main"),
    "jxl_jpeg_transcoder.py": ("should_process", "_record_source_ids_at_planning",
                               "_refuse_if_source_changed", "encode_one_transcode",
                               "decode_one_transcode", "decode_to_image",
                               "_move_dest_from_staging", "_damaged_output_why",
                               "_foreign_overwrite_filter", "_provenance_filter",
                               "_export_over_master_why",
                               "_plan_would_delete_source", "_check_derivative_targets",
                               "_existing_jpeg_twin", "_archives_onto_their_jpeg",
                               "_existing_output_or_error", "_delete_transcoded_sources",
                               "_delete_converted_sources", "process_group_transcode",
                               "process_group_convert", "_dry_edited_exports",
                               "_lossy_decode_keep_reason"),
    "jxl_recompressor.py": ("_would_skip", "convert_one", "_foreign_overwrite_refusals",
                            "_sweep_swap_leftovers", "_replace_in_place",
                            "_gate_cheap_checks", "_delete_gate", "main"),
    # Round 123 (the checker's N-2/N-3): the shared deciders too.
    "jxl_photo_common.py": ("_capture_output_identity", "_delete_partial_if_written",
                            "_promote_from_staging", "_tagbox_state",
                            "_tagbox_mark_problem", "_tagbox_carry_problem",
                            # Round 126: moved here from the encoder.
                            "_set_failed_output_aside", "_write_not_perfect_file"),
}


@pytest.mark.parametrize("script", sorted(_DECIDERS))
def test_u31_no_exists_call_in_a_function_that_decides_an_overwrite_or_delete(script):
    src = (SCRIPTS / script).read_text(encoding="utf-8")
    tree = ast.parse(src)
    found, seen = [], set()
    names = set(_DECIDERS[script])

    def walk(node, inside):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if child.name in names:
                    seen.add(child.name)
                walk(child, inside or child.name in names)
                continue
            if (inside and isinstance(child, ast.Call)
                    and isinstance(child.func, ast.Attribute)
                    and child.func.attr in ("exists", "lexists")):
                found.append(f"{child.lineno}: {ast.get_source_segment(src, child)}")
            walk(child, inside)
    walk(tree, False)
    missing = names - seen
    assert not missing, f"renamed? {missing}"
    assert not found, found


# ------------------------------------------------------------------ U-33

def _icc(kind):
    from PIL import ImageCms
    tr = _mod("jxl_jpeg_transcoder.py")
    if kind == "adobe":
        return Path(tr._get_adobergb_icc_path()).read_bytes()
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


@needs_tools
@needs_magick
def test_u33_a_profile_named_with_brackets_is_the_one_converted_to(tmp_path):
    root = tmp_path / HOSTILE
    icc_dir = root / "icc [FINAL] 松田山"
    icc_dir.mkdir(parents=True)
    wanted = _icc("adobe")
    (icc_dir / "Printer [v2].icc").write_bytes(wanted)
    # The names ImageMagick's glob of `Printer [v2].icc` matches.
    (icc_dir / "Printer 2.icc").write_bytes(_icc("srgb"))
    (icc_dir / "Printer v.icc").write_bytes(_icc("srgb"))
    tifs, jxls = root / "tifs", root / "jxls"
    _tiff(tifs / "p [1].tif")
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", "none", tifs, jxls, "--mode", "0",
                   "--distance", "0", "--workers", "1")
    assert rc == 0, out[-3000:]
    exp = root / "exp"
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", "none", jxls, exp, "--mode", "0",
                   "--force-convert", "--format", "jpeg", "--icc-profile",
                   icc_dir / "Printer [v2].icc", "--workers", "1")
    assert rc == 0, out[-4000:]
    jpgs = _files(exp, ".jpg")
    assert len(jpgs) == 1, out[-3000:]
    with Image.open(jpgs[0]) as im:
        assert im.info.get("icc_profile") == wanted


# ------------------------------------------------------------------ U-34

def test_u34_the_settings_reset_never_writes_over_an_earlier_copy(tmp_path):
    wp = _mod_wrapper()
    cfg = tmp_path / HOSTILE / ".jxl_tools_config.json"
    cfg.parent.mkdir()
    cfg.write_text('{"new": 1}', encoding="utf-8")
    (cfg.parent / (cfg.name + ".bak")).write_text("first copy", encoding="utf-8")
    (cfg.parent / (cfg.name + ".bak2")).write_text("second copy", encoding="utf-8")
    assert wp._free_backup_name(cfg).name == cfg.name + ".bak3"
    made = wp._copy_to_free_backup(cfg)
    assert made.name == cfg.name + ".bak3"
    assert made.read_text(encoding="utf-8") == '{"new": 1}'
    assert (cfg.parent / (cfg.name + ".bak")).read_text(encoding="utf-8") == "first copy"
    assert (cfg.parent / (cfg.name + ".bak2")).read_text(encoding="utf-8") == "second copy"


def _mod_wrapper():
    if "wp" not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location("r122_wrapper",
                                                          str(SCRIPTS / "jxl_photo.py"))
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS["wp"] = m
    return _MODS["wp"]


class _Response:
    def __init__(self, data):
        self.data, self.headers = data, {"Content-Length": str(len(data))}

    def read(self, n=-1):
        out, self.data = self.data[:n], self.data[n:]
        return out

    def close(self):
        pass


@pytest.mark.parametrize("sha_ok", [False, True])
def test_u34_the_download_never_touches_a_file_of_the_same_name(tmp_path, monkeypatch,
                                                                sha_ok):
    """The user's own `x.zip`, `x.zip.part` and `<unit>-<version>.tmp` in the
    tools folder stay as they are, whatever the download does."""
    import hashlib
    wp = _mod_wrapper()
    data = b"not really a zip"
    spec = {"version": "9.9.9", "url": "https://example.invalid/x.zip",
            "sha256": hashlib.sha256(data).hexdigest() if sha_ok else "0" * 64,
            "archive": "x.zip"}
    monkeypatch.setitem(wp._SETUP_TESTED_TOOLS, "libjxl", spec)
    base = tmp_path / HOSTILE / "tools"
    base.mkdir(parents=True)
    keep = {base / "x.zip": b"user zip", base / "x.zip.part": b"user part"}
    for p, b in keep.items():
        p.write_bytes(b)
    tmpdir = base / "libjxl-9.9.9.tmp"
    tmpdir.mkdir()
    (tmpdir / "mine.txt").write_bytes(b"user folder")
    ui = wp.ScriptedUI({"setup.download": True})
    got = wp._download_tested("libjxl", base, ui,
                              opener=lambda req, timeout=None: _Response(data))
    assert got is None                     # not a real archive / wrong hash
    for p, b in keep.items():
        assert p.read_bytes() == b, p
    assert (tmpdir / "mine.txt").read_bytes() == b"user folder"
    left = sorted(p.name for p in base.iterdir())
    assert left == sorted(["x.zip", "x.zip.part", "libjxl-9.9.9.tmp"]), left


# ------------------------------------------------------------------ U-30 / D-7

# (distance, floor) on both sides of every bound of the owner's table.
_FLOOR_CASES = [(0.05, 32.0), (0.1, 32.0), (0.1001, 25.0), (0.25, 25.0), (0.2501, 22.0),
                (0.5, 22.0), (0.5001, 20.0), (1.0, 20.0), (1.0001, 20.0), (3.0, 20.0)]


@pytest.mark.parametrize("distance,floor", _FLOOR_CASES)
def test_u30_the_floor_goes_by_the_distance(distance, floor):
    for script in ("jxl_tiff_encoder.py", "jxl_recompressor.py"):
        assert _mod(script)._lossy_psnr_floor(distance) == floor, script


def test_u30_one_table_never_below_the_setting(monkeypatch):
    c = _mod("jxl_tiff_encoder.py")._common
    assert c._LOSSY_PSNR_FLOORS == ((0.1, 32.0), (0.25, 25.0), (0.5, 22.0), (1.0, 20.0))
    enc = _mod("jxl_tiff_encoder.py")
    assert enc._lossy_psnr_floor(None) == enc.VERIFY_LOSSY_MIN_PSNR == 20.0
    assert enc._lossy_psnr_floor(float("nan")) == 20.0
    monkeypatch.setattr(enc, "VERIFY_LOSSY_MIN_PSNR", 30.0)
    assert enc._lossy_psnr_floor(0.05) == 32.0 and enc._lossy_psnr_floor(0.3) == 30.0
    monkeypatch.setattr(enc, "VERIFY_LOSSY_MIN_PSNR", 40.0)
    assert enc._lossy_psnr_floor(0.05) == 40.0


def _shifted(src, psnr):
    """`src` (uint16) moved by a constant whose MSE gives exactly `psnr` dB."""
    delta = 65535.0 / (10 ** (psnr / 20.0))
    return np.clip(src.astype(np.float64) + delta, 0, 65535).round().astype(np.uint16)


@pytest.mark.parametrize("distance,floor", [c for c in _FLOOR_CASES if c[0] <= 1.0])
@pytest.mark.parametrize("side", ["above", "below"])
def test_u30_the_encoder_s_check_holds_each_floor(tmp_path, monkeypatch, distance, floor,
                                                  side):
    enc = _mod("jxl_tiff_encoder.py")
    d = tmp_path / HOSTILE
    tif = _tiff(d / "DSC_0001 (2).tif", w=64, h=48)
    import tifffile
    src = tifffile.imread(str(tif)) // 4 + 16000        # no clipping at +delta
    tifffile.imwrite(str(tif), src, photometric="rgb")
    target = floor + (0.4 if side == "above" else -0.4)
    monkeypatch.setattr(enc, "_decode_jxl_for_verify",
                        lambda *a, **k: _shifted(src, target))
    ok, detail = enc._verify_roundtrip_page(tif, 0, tif, distance)
    assert ok is (side == "above"), detail
    if side == "below":
        assert f"below the {floor} dB floor" in detail, detail


@pytest.mark.parametrize("distance,floor", [c for c in _FLOOR_CASES if c[0] <= 1.0])
@pytest.mark.parametrize("side", ["above", "below"])
def test_u30_the_recompressor_s_check_holds_each_floor(tmp_path, monkeypatch, distance,
                                                       floor, side):
    rec = _mod("jxl_recompressor.py")
    rng = np.random.default_rng(3)
    src = (rng.random((48, 64, 3)) * 30000 + 16000).astype(np.uint16)
    target = floor + (0.4 if side == "above" else -0.4)
    calls = []

    def fake(path, tmp, **k):
        calls.append(path)
        return src if len(calls) == 1 else _shifted(src, target)
    monkeypatch.setattr(rec, "_decode_jxl_for_verify", fake)
    ok, detail = rec._verify_roundtrip_jxl(tmp_path / "a.jxl", tmp_path / "b.jxl", 0,
                                           distance)
    assert ok is (side == "above"), detail
    if side == "below":
        assert f"below the {floor} dB floor" in detail, detail


def test_u30_the_adopt_scan_keeps_its_own_floor(tmp_path, monkeypatch):
    """ADOPT_MIN_PSNR (35 dB) is passed by the adopt scan and wins over the
    table (32 dB at d=0.1): an output at 33 dB is not adopted."""
    enc = _mod("jxl_tiff_encoder.py")
    d = tmp_path / HOSTILE
    tif = _tiff(d / "DSC_0002 (2).tif", w=64, h=48)
    import tifffile
    src = tifffile.imread(str(tif)) // 4 + 16000
    tifffile.imwrite(str(tif), src, photometric="rgb")
    monkeypatch.setattr(enc, "_decode_jxl_for_verify", lambda *a, **k: _shifted(src, 33.0))
    assert enc._verify_roundtrip_page(tif, 0, tif, 0.1)[0] is True
    ok, detail = enc._verify_roundtrip_page(tif, 0, tif, 0.1, min_psnr=enc.ADOPT_MIN_PSNR)
    assert ok is False and "below the 35.0 dB floor" in detail, detail


# ------------------------------------------------------------------ round 123, N-2

def test_n2_an_output_that_cannot_be_looked_at_is_never_taken_for_a_partial(tmp_path,
                                                                           monkeypatch):
    """The checker's N-2: _capture_output_identity said None ("nothing there")
    for an output it could not look at, and _delete_partial_if_written then
    deleted that file after a failed write as if it were this run's partial."""
    tr = _mod("jxl_jpeg_transcoder.py")
    c = tr._common
    out = tmp_path / "写真 [a] b" / "x.jxl"
    out.parent.mkdir()
    out.write_bytes(b"someone else's archive")
    real = c._path_state
    monkeypatch.setattr(c, "_path_state",
                        lambda p: c.PATH_UNREADABLE if Path(p) == out else real(p))
    ident = c._capture_output_identity(out, out)
    assert ident is not None
    out.write_bytes(b"someone else's archive, rewritten")     # would look "changed"
    c._delete_partial_if_written(out, out, ident)
    assert out.exists()


def test_n2_a_move_out_of_staging_onto_a_name_that_cannot_be_looked_at_does_not_begin(
        tmp_path, monkeypatch):
    tr = _mod("jxl_jpeg_transcoder.py")
    c = tr._common
    staged = tmp_path / "staging" / "x.jxl"
    staged.parent.mkdir()
    staged.write_bytes(b"new")
    final = tmp_path / "写真 [a] b" / "x.jxl"
    final.parent.mkdir()
    final.write_bytes(b"old")
    real = c._path_state
    monkeypatch.setattr(c, "_path_state",
                        lambda p: c.PATH_UNREADABLE if Path(p) == final else real(p))
    assert c._promote_from_staging(tr._G, staged, final) is False
    assert final.read_bytes() == b"old" and staged.read_bytes() == b"new"
    assert [p.name for p in final.parent.iterdir()] == ["x.jxl"]
