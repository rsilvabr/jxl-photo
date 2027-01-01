"""Shared by the four test files of round 128 (v2.31.3-dev1): real files in a
hostile folder, the scripts run as the user runs them. The scripts under test
can be another checkout (JXLPHOTO_SCRIPTS_UNDER_TEST=<a git archive of
v2.31.2>, common module included): the pre-fix proofs."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
HOSTILE = "旅 [v1] 100%off"
NAME = "写真 (1)"
needs_tools = pytest.mark.skipif(
    not all(shutil.which(t) for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool on PATH")
FIXTURES = Path(os.environ.get("JXLPHOTO_FIXTURES") or r"E:\TESTE")
_MODS = {}


def load(name):
    """The script `name` under test, as a module of its own."""
    if name not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(f"r128_{name}",
                                                          str(SCRIPTS / f"{name}.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS[name] = mod
    return _MODS[name]


def profile():
    """A matrix profile that is not sRGB (Capture One's ProPhoto)."""
    sys.path.insert(0, str(REPO / "tests"))
    from _icc_fixtures import romm_toe_icc
    return romm_toe_icc()


def env(tmp):
    (tmp / "appdata").mkdir(exist_ok=True)
    return {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "",
            "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
            "APPDATA": str(tmp / "appdata"), "PYTHONIOENCODING": "utf-8", "COLUMNS": "400"}


def run(tmp, script, *args, extra_env=None):
    """(exit code, output) of one run of a script."""
    r = subprocess.run([sys.executable, str(SCRIPTS / f"{script}.py")] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600, env={**env(tmp), **(extra_env or {})},
                       stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def summary(out):
    for line in out.split("\n"):
        if line.startswith("##JXLSUM## "):
            return json.loads(line[len("##JXLSUM## "):])
    raise AssertionError(f"no ##JXLSUM## line:\n{out[-3000:]}")


def picture(seed=0, h=120, w=180):
    """A photo-like 16-bit image."""
    r = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w]
    a = np.stack([x * 330 + seed * 7, y * 500, (x + y) * 200], -1) + r.integers(0, 900, (h, w, 3))
    return np.clip(a, 0, 65535).astype(np.uint16)


def dated(path, seconds):
    """The file's date, `seconds` from now."""
    t = time.time() + seconds
    os.utime(path, (t, t))


def tag(path, *args):
    """ExifTool on one file, whatever its name."""
    r = subprocess.run(["exiftool", "-q", "-overwrite_original", "-charset", "filename=utf8",
                        *args, "-@", "-"], input=f"{path}\n", text=True, encoding="utf-8",
                       capture_output=True)
    assert r.returncode == 0, r.stderr


def shot(path):
    """Makes a TIFF a camera's photo: a capture time with an exposure, the same in every
    version of it. (A run that deletes asks one without for a proof, 3.0.0-beta2.)"""
    load("jxl_photo_common")._tiff_patch_page(str(path), 0, subdirs={"ExifIFD": {
        33434: (5, 1, b"\x01\0\0\0\x7d\0\0\0"),
        36867: (2, 20, b"2024:01:01 10:00:00\0")}, "GPS": {}, "Interop": {}}, src_bo="<")
    return path


def read(path, *tags):
    """{tag: value} as ExifTool reads them."""
    r = subprocess.run(["exiftool", "-j", "-G1", "-charset", "filename=utf8", *tags, "-@", "-"],
                       input=f"{path}\n", text=True, encoding="utf-8", capture_output=True)
    return json.loads(r.stdout or "[{}]")[0]


def relation(path):
    v = read(path, "-XMP-dc:Relation").get("XMP-dc:Relation")
    return v if isinstance(v, list) else ([v] if v else [])
