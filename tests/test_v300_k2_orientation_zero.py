#!/usr/bin/env python3
"""3.0.0-dev2 (K2): an EXIF Orientation of 0 means "none" (a phone's screenshot,
some JPEGs). tifffile says "0 is not a valid ORIENTATION" where it reads such a
TIFF, and every script took the word for damage: the decoder threw its own new
TIFF away, the encoder called the photo cut short. It is carried as it is now,
and any other wrong number there is still refused.

Another checkout can be tested: JXLPHOTO_SCRIPTS_UNDER_TEST.
"""
import numpy as np
import pytest
import tifffile

from _r128_helpers import HOSTILE, needs_tools, read, run, summary, tag
from _r130_helpers import DELETE, FAST, holds, pixels, scene, write_jpeg, write_png

pytestmark = needs_tools
ENC, DEC = "jxl_tiff_encoder", "jxl_tiff_decoder"
REC, TRA = "jxl_recompressor", "jxl_jpeg_transcoder"


def orientation(path):
    return read(path, "-n", "-IFD0:Orientation").get("IFD0:Orientation")


def tiff(path, value=0, seeds=(1,)):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tifffile.TiffWriter(str(path)) as t:
        for n in seeds:
            t.write(pixels(scene(n)), photometric="rgb", metadata=None,
                    extratags=[(274, 3, 1, value, True)])
    return path


@pytest.fixture
def lib(tmp_path):
    return tmp_path / HOSTILE


def good(tmp, script, *args, made=1):
    rc, out = run(tmp, script, *args, "--summary-json")
    s = summary(out)
    assert (rc, s["ok"], s["errors"], s["not_perfect"]) == (0, made, 0, []), out[-3000:]


@pytest.mark.parametrize("route", ["packed jpeg", "jpeg", "png"])
def test_a_master_with_orientation_0_comes_back_as_a_tiff(tmp_path, lib, route):
    src = (write_png if route == "png" else write_jpeg)(
        lib / "in" / ("写真.png" if route == "png" else "写真.jpg"), 1)
    tag(src, "-n", "-IFD0:Orientation=0")
    how = "--force-transcode" if route == "packed jpeg" else "--force-convert"
    good(tmp_path, TRA, lib / "in", lib / "jxl", how, "--mode", "0")
    good(tmp_path, DEC, lib / "jxl", lib / "tif", "--mode", "0")
    out = lib / "tif" / "写真.tif"
    assert holds(out) == 1 and orientation(out) == 0


def test_a_tiff_with_orientation_0_there_and_back_with_deletes(tmp_path, lib):
    """Both delete gates read the TIFF again: they must not stop at the 0."""
    t = tiff(lib / "in" / "scan [1].tif", seeds=(1, 2))
    was = tifffile.imread(str(t), key=0)
    good(tmp_path, ENC, lib / "in", lib / "jxl", "--mode", "0", "--distance", "0", *FAST, *DELETE,
         made=2)          # one JXL a page
    assert not t.exists()
    assert [orientation(f) for f in sorted((lib / "jxl").glob("*.jxl"))] == [0, 0]
    good(tmp_path, DEC, lib / "jxl", lib / "back", "--mode", "0", *DELETE)
    assert not list((lib / "jxl").glob("*.jxl"))
    back = lib / "back" / t.name
    assert np.array_equal(tifffile.imread(str(back), key=0), was) and orientation(back) == 0


def test_the_smaller_copies(tmp_path, lib):
    tiff(lib / "in" / "a.tif")
    good(tmp_path, ENC, lib / "in", lib / "jxl", "--mode", "0", "--distance", "0", *FAST)
    good(tmp_path, REC, lib / "jxl", lib / "small", "--mode", "0", "--distance", "1", *FAST)
    good(tmp_path, TRA, lib / "jxl", lib / "jpg", "--force-convert", "--decode", "--mode", "0")
    assert orientation(lib / "small" / "a.jxl") == 0


@pytest.mark.parametrize("value", [9, 100])
def test_another_wrong_number_is_still_a_damage(tmp_path, lib, value):
    tiff(lib / "in" / "a.tif", value)
    rc, out = run(tmp_path, ENC, lib / "in", lib / "jxl", "--mode", "0", *FAST)
    assert rc == 1 and f"{value} is not a valid ORIENTATION" in out, out[-2000:]
    assert not list(lib.rglob("*.jxl"))
