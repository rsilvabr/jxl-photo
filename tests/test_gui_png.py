"""The window's own PNG writer (gui/imaging.py: make_png) and cjxl's limit: tests/test_png_large_idat.py says why."""
import sys
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
pytest.importorskip("tifffile")
import jxl_photo_common as common  # noqa: E402
from gui import imaging  # noqa: E402
from test_png_large_idat import chunks, picture  # noqa: E402


@pytest.mark.parametrize("a", [picture(700, 90), picture(700, 90, 1)], ids=["rgb", "grey"])
def test_several_chunks_hold_the_same_picture(monkeypatch, a):
    whole = imaging.make_png(a, b"profile")
    one = [d for n, d in chunks(whole) if n == b"IDAT"]
    monkeypatch.setattr(imaging, "IDAT", len(one[0]) + 1)
    assert len(one) == 1 and imaging.make_png(a, b"profile") == whole
    monkeypatch.setattr(imaging, "IDAT", len(one[0]))
    many = [d for n, d in chunks(imaging.make_png(a, b"profile")) if n == b"IDAT"]
    assert len(many) > 1 and b"".join(many) == one[0]


def test_the_limit_is_that_of_the_scripts():
    assert imaging.IDAT == common._PNG_IDAT_LIMIT
