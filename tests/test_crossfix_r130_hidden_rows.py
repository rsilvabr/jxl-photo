"""Round 130 (2.31.3-dev4), #1135: rows of picture an uncompressed strip holds
below the last one the TIFF's header names were lost, and the TIFF deleted."""
import struct

import numpy as np
import pytest
import tifffile

from _r129_helpers import own
from _r130_helpers import (DELETE, FAST, HOSTILE, needs_tools, pixels, relation, run, scene,
                           set_date)

def _tiff(path, a, rows, per_strip=None):
    """A TIFF whose header names the first `rows` rows of `a`: the rest is in
    its last strip."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(str(path), a, photometric="rgb" if a.ndim == 3 else "minisblack",
                     metadata=None, rowsperstrip=per_strip or a.shape[0], software="Capture One")
    if rows != a.shape[0]:
        b = bytearray(path.read_bytes())
        with tifffile.TiffFile(str(path)) as t:
            at = t.pages[0].tags[257].valueoffset
        b[at:at + 2] = struct.pack("<H", rows)
        path.write_bytes(bytes(b))
    return path


A = pixels(scene(1))                        # 160 x 240, 16 bits


@needs_tools
@pytest.mark.parametrize("how", ["colour", "grey"])
def test_hidden_rows_keep_the_tiff(tmp_path, how):
    d = tmp_path / HOSTILE
    t = _tiff(d / "a.tif", A if how == "colour" else A[..., 0], 80)
    go = (d, "--mode", "8", "--distance", "0", "--scan-distance", "0", *FAST, *DELETE)
    rc, out = run(tmp_path, "jxl_tiff_encoder", *go)
    assert rc == 0 and t.exists(), out[-3000:]
    assert "rows of picture below the last one its header names" in out
    assert "jxlphoto-leftout:picture:hidden-rows" in relation(d / "a.jxl")
    set_date(t, 1.7e9)
    rc, out = run(tmp_path, "jxl_tiff_encoder", *go, "--sync", "--delete-skipped")
    assert rc == 0 and t.exists(), out[-3000:]


def _hidden(path):
    enc = own("jxl_tiff_encoder")
    with tifffile.TiffFile(str(path)) as t:
        return enc._hidden_rows(t, t.pages[0])


def test_what_is_no_hidden_picture(tmp_path):
    """Exact strips, a few bytes too many, a last strip padded to its full
    length, tiles, a compressed page."""
    d = tmp_path / HOSTILE
    assert _hidden(_tiff(d / "hidden.tif", A, 80))
    assert not _hidden(_tiff(d / "exact.tif", A, 160))
    assert not _hidden(_tiff(d / "strips.tif", A, 160, per_strip=7))
    for name, pad in (("padded", np.zeros((40, 240, 3), np.uint16)),
                      ("white", np.full((40, 240, 3), 65535, np.uint16))):
        assert not _hidden(_tiff(d / f"{name}.tif", np.concatenate([A, pad]), 160)), name
    t = _tiff(d / "few.tif", A, 160)
    b = bytearray(t.read_bytes())
    with tifffile.TiffFile(str(t)) as f:
        tag = f.pages[0].tags[279]
    b[tag.valueoffset:tag.valueoffset + 4] = struct.pack("<I", A.nbytes + 100)
    t.write_bytes(bytes(b) + bytes(range(100)))
    assert not _hidden(t)
    for name, kw in (("tiles", {"tile": (64, 64)}), ("deflate", {"compression": "zlib"})):
        tifffile.imwrite(str(d / f"{name}.tif"), A, photometric="rgb", metadata=None, **kw)
        assert not _hidden(d / f"{name}.tif"), name
