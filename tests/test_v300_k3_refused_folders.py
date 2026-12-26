"""3.0.0-dev3 (K3): a work folder that refuses writes ends the run with a line.

tempfile's mkstemp and mkdtemp try again without end in such a folder on Windows
before Python 3.13 (#1143, mended then for the setup only): a run whose TEMP_DIR
or --staging pointed there hung at its first temp, one core busy, and so did an
encode with such an --icc-cache-dir."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from test_v2313_last_minors import refused

tifffile = pytest.importorskip("tifffile")
Image = pytest.importorskip("PIL.Image")
REPO = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or Path(__file__).resolve().parent.parent)
pytestmark = [pytest.mark.skipif(os.name != "nt", reason="the rights are Windows'"),
              pytest.mark.skipif(any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
                                 reason="needs cjxl, djxl and exiftool")]


def _photos(d):
    d.mkdir()
    a = (np.random.default_rng(1).random((40, 60, 3)) * 65535).astype(np.uint16)
    from PIL import ImageCms
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    tifffile.imwrite(d / "a.tif", a, photometric="rgb", metadata=None,
                     extratags=[(34675, 7, len(icc), icc, True)])
    Image.fromarray((a >> 8).astype(np.uint8)).save(d / "b.jpg")
    subprocess.run(["cjxl", str(d / "b.jpg"), str(d / "c.jxl"), "-d", "1", "-j", "0", "-e", "1"],
                   check=True, capture_output=True)


def _run(tmp_path, script, *args, settings=None):
    env = dict(os.environ, PYTHONUTF8="1", JXLPHOTO_LOG_DIR=str(tmp_path / "logs"),
               JXLPHOTO_SETTINGS="")
    if settings:
        f = tmp_path / "settings.json"
        f.write_text(json.dumps(settings), "utf-8")
        env["JXLPHOTO_SETTINGS"] = str(f)
    return subprocess.run([sys.executable, str(REPO / script), str(tmp_path / "in"),
                           str(tmp_path / "out"), "--mode", "0", "--workers", "1", *args],
                          env=env, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", stdin=subprocess.DEVNULL, timeout=60)


SCRIPTS = {"jxl_tiff_encoder": [], "jxl_tiff_decoder": [], "jxl_recompressor": ["--distance", "2"],
           "jxl_jpeg_transcoder": ["--force-transcode"]}


@pytest.mark.parametrize("what, rights", [
    ("TEMP_DIR", "WD,AD"), ("TEMP_DIR", "AD"), ("TEMP_DIR, a dry run", "WD,AD"),
    ("staging", "WD,AD")])
@pytest.mark.parametrize("script", SCRIPTS)
def test_a_work_folder_that_refuses_writes_ends_the_run(tmp_path, script, what, rights):
    _photos(tmp_path / "in")
    work = tmp_path / "work"
    work.mkdir()
    more, settings = list(SCRIPTS[script]), None
    if what == "staging":
        more += ["--staging", str(work)]
    else:
        settings = {script: {"TEMP_DIR": str(work)}}
        more += ["--dry-run"] if "dry" in what else []
    with refused(work, rights):
        r = _run(tmp_path, f"{script}.py", *more, settings=settings)
    assert r.returncode in (1, 2), r.stdout[-1500:]
    assert "not usable" in r.stdout + r.stderr and str(work) in r.stdout + r.stderr
    assert not list(work.iterdir()) and not list(tmp_path.glob("out/*.jxl"))


def test_an_icc_cache_that_refuses_writes_only_loses_the_cache(tmp_path):
    _photos(tmp_path / "in")
    cache = tmp_path / "cache"
    cache.mkdir()
    with refused(cache):
        r = _run(tmp_path, "jxl_tiff_encoder.py", "--icc-cache-dir", str(cache),
                 "--icc-png-strategy", "cautious", "--distance", "1")
    assert r.returncode == 0, r.stdout[-1500:]
    assert "Failed to save ICC cache" in r.stdout
    assert (tmp_path / "out" / "a.jxl").exists()


def test_the_probe_leaves_nothing(tmp_path):
    import jxl_photo_common as com
    assert com._takes_no_file(tmp_path) is None and not list(tmp_path.iterdir())
    assert com._takes_no_file(tmp_path / "not there")
