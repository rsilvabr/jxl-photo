#!/usr/bin/env python3
"""T0b: a lossy JXL of another program in a wide colour space gives its TIFF.

cjxl -d 1 of a ProPhoto photo stores the space by its numbers, not the
profile. The decoder gave the TIFF djxl's own profile of that space, rightly,
and its check then called it another profile than the JXL's: error, no TIFF.
"""
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import jxl_photo_common as com
import jxl_recompressor as rec
import jxl_tiff_decoder as dec

REPO = Path(__file__).resolve().parent.parent
_TOOLS = ("cjxl", "djxl", "exiftool")
pytestmark = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                reason=f"needs {', '.join(_TOOLS)} on PATH")
PROPHOTO = rec._build_matrix_trc_icc(
    "ProPhoto g1.8 (test)", [(0.7347, 0.2653), (0.1596, 0.8404), (0.0366, 0.0001)],
    (0.3457, 0.3585), 1.8)


def _jxl(folder, *args):
    from PIL import Image
    folder.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:96, 0:128]
    a = np.stack([x * 2, y * 2, x + y], -1).astype("uint8")
    png, jxl = folder / "写真 [1].png", folder / "写真 [1].jxl"
    Image.fromarray(a).save(png, icc_profile=PROPHOTO)
    r = subprocess.run(["cjxl", str(png), str(jxl), *args], capture_output=True, check=False)
    assert r.returncode == 0, r.stderr
    png.unlink()
    return jxl


def _djxl_profile(jxl):
    icc = jxl.with_suffix(".icc")
    r = subprocess.run(["djxl", str(jxl), str(jxl.with_suffix(".ppm")),
                        f"--orig_icc_out={icc}"], capture_output=True, check=False)
    assert r.returncode == 0, r.stderr
    return icc.read_bytes()


@pytest.mark.parametrize("distance", ["0", "1"])
def test_the_tiff_comes_back_in_the_jxls_own_space(tmp_path, distance):
    import tifffile
    jxl = _jxl(tmp_path / "吾妻山 [FINAL] 5%", "-d", distance)
    fields = com._header_fields(jxl)
    assert fields["icc"] is (distance == "0")
    out = tmp_path / "T 菜の花"
    r = subprocess.run([sys.executable, str(REPO / "jxl_tiff_decoder.py"), str(jxl), str(out),
                        "--mode", "2", "--workers", "1"], capture_output=True, check=False,
                       text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                       env={**os.environ, "JXLPHOTO_LOG_DIR": str(tmp_path / "logs")})
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    with tifffile.TiffFile(next(out.glob("*.tif"))) as t:
        icc = bytes(t.pages[0].tags[34675].value)
    assert icc == _djxl_profile(jxl)
    assert icc[4:8] == (b"jxl " if distance == "1" else PROPHOTO[4:8])


def test_another_profile_is_still_another_profile(tmp_path):
    jxl = _jxl(tmp_path / "x [1]", "-d", "1")
    own = _djxl_profile(jxl)
    for icc, want in ((own, 0), (PROPHOTO, 1), (own[:-1] + bytes([own[-1] ^ 1]), 1)):
        seen = []
        com._codestream_icc_diff(jxl, tmp_path / "x.tif", "codestream", icc,
                                 lambda *a, seen=seen: seen.append(a), dec._G)
        assert len(seen) == want and all(s[2] == "changed" for s in seen), seen
    assert struct.unpack(">I", own[:4])[0] == len(own)
