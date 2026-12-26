"""cjxl refuses a PNG with an IDAT chunk of 1 GiB: 16-bit RGB from some 178 megapixels on could not be
converted ("Getting pixel data failed"). What reaches that is written in several chunks; anything smaller
stays byte for byte what it was."""
import io
import os
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jxl_photo_common as common  # noqa: E402
import jxl_recompressor  # noqa: E402
import jxl_tiff_encoder  # noqa: E402

from PIL import Image  # noqa: E402


def chunks(png):
    out, at = [], 8
    while at < len(png):
        n, name = struct.unpack(">I4s", png[at:at + 8])
        data = png[at + 8:at + 8 + n]
        assert struct.unpack(">I", png[at + 8 + n:at + 12 + n])[0] == zlib.crc32(name + data)
        out.append((name, data))
        at += 12 + n
    return out


def picture(h, w, c=3, kind=np.uint16):
    a = np.random.default_rng(3).integers(0, np.iinfo(kind).max, (h, w, c), kind)
    return a[..., 0] if c == 1 else a


@pytest.mark.parametrize("a", [picture(700, 90), picture(700, 90, 1), picture(40, 60, kind=np.uint8)], ids=["rgb", "grey", "8 bit"])
def test_several_chunks_hold_the_same_picture(monkeypatch, a):
    def write(x):
        return common.make_png_bytes(x, b"profile")
    whole = write(a)
    one = [d for n, d in chunks(whole) if n == b"IDAT"]
    assert len(one) == 1
    monkeypatch.setattr(common, "_PNG_IDAT_LIMIT", len(one[0]) + 1)                # one byte below the limit: as ever
    assert write(a) == whole
    monkeypatch.setattr(common, "_PNG_IDAT_LIMIT", len(one[0]))                    # at the limit
    cut = chunks(write(a))
    many = [d for n, d in cut if n == b"IDAT"]
    assert len(many) > 1 and max(map(len, many)) <= len(one[0]) // 4 and b"".join(many) == one[0]
    assert [c for c in cut if c[0] != b"IDAT"] == [c for c in chunks(whole) if c[0] != b"IDAT"] and cut[-1][0] == b"IEND"
    if a.dtype == np.uint8:
        assert np.array_equal(np.array(Image.open(io.BytesIO(write(a)))), a)


def test_all_scripts_use_that_writer():
    assert jxl_tiff_encoder.make_png_bytes is jxl_recompressor.make_png_bytes is common.make_png_bytes
    assert common._PNG_IDAT_LIMIT == 1 << 30


def free_memory():
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("n", ctypes.c_ulong), ("load", ctypes.c_ulong), *((x, ctypes.c_ulonglong) for x in ("total", "free", "tp", "fp", "tv", "fv", "fe"))]
    s = Status()
    s.n = ctypes.sizeof(s)
    return s.free if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else 0


@pytest.mark.skipif(os.name != "nt" or not shutil.which("cjxl") or free_memory() < 16 << 30, reason="needs cjxl and 16 GB of free memory")
def test_two_hundred_megapixels_for_real():
    a = np.zeros((11600, 17400, 3), np.uint16)
    a[::7, ::5] = 9000
    png = common.make_png_bytes(a)
    assert len(png) > 1 << 30
    r = subprocess.run([shutil.which("cjxl"), "-", "-", "-d", "1", "-e", "1", "--quiet"], input=png, capture_output=True)
    assert r.returncode == 0 and len(r.stdout) > 10000, r.stderr[-300:]
