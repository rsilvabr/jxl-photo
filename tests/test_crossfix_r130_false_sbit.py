"""Round 130 (2.31.3-dev4), #1136: a PNG whose sBIT chunk names fewer bits than
its pixels hold became a "lossless" JXL of those bits, and the PNG was deleted."""
import struct
import zlib

import numpy as np
import pytest

from _r130_helpers import DELETE, HOSTILE, needs_tools, pixels, run, scene

A = pixels(scene(1))                        # 160 x 240, 16 bits


def _png(path, a, sbit):
    import imagecodecs
    b = imagecodecs.png_encode(a)
    c = struct.pack(">I", len(sbit)) + b"sBIT" + bytes(sbit)
    c += struct.pack(">I", zlib.crc32(c[4:]))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b[:33] + c + b[33:])
    return path


def _convert(tmp_path, *args, distance="0"):
    return run(tmp_path, "jxl_jpeg_transcoder", tmp_path / HOSTILE, "--mode", "8",
               "--force-convert", "--distance", distance, "--effort", "1", *args)


@needs_tools
def test_a_false_sbit_keeps_the_png(tmp_path):
    """Real 16-bit samples, sBIT 8: cjxl keeps 8 bits, "lossless"."""
    p = _png(tmp_path / HOSTILE / "a.png", A, (8, 8, 8))
    rc, out = _convert(tmp_path, *DELETE)
    assert rc == 1 and p.exists() and not (p.parent / "a.jxl").exists(), out[-3000:]
    assert "sBIT chunk names 8 significant bits, its pixels hold more" in out
    assert "magick in.png out.png" in out


@needs_tools
@pytest.mark.parametrize("bits", [(12, 12, 12), (10, 10, 10), (8, 8, 8), (5, 6, 5)], ids=str)
@pytest.mark.parametrize("wide", ["zeros", "repetition", "scaled"])
def test_a_true_sbit_goes_through(tmp_path, bits, wide):
    a = np.zeros_like(A)
    for c, s in enumerate(bits):
        v = (A[..., c] >> (16 - s)).astype(np.uint32)
        if wide == "zeros":
            v = v << (16 - s)
        elif wide == "scaled":
            v = np.rint(v * (65535 / (2 ** s - 1))).astype(np.uint32)
        else:
            r, left = v << (16 - s), 16 - s
            while left > 0:
                left -= s
                r |= (v << left) if left >= 0 else (v >> -left)
            v = r
        a[..., c] = v
    p = _png(tmp_path / HOSTILE / "a.png", a, bits)
    rc, out = _convert(tmp_path, *DELETE)
    assert rc == 0 and not p.exists(), out[-3000:]


@needs_tools
def test_a_false_sbit_of_a_lossy_conversion_is_not_concerned(tmp_path):
    p = _png(tmp_path / HOSTILE / "a.png", A, (8, 8, 8))
    rc, out = _convert(tmp_path, *DELETE, distance="0.5")
    assert rc == 0 and not p.exists(), out[-3000:]
