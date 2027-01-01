"""Round 129 (2.31.3-dev3), #1123: the recompressor never replaces a master by
a smaller copy of it. The way there: archive with a delete, recompress into
another folder (the master now lives there), decode or export back at 8 bits or
with --none, archive that copy, whose place is free, recompress again."""
import numpy as np
import pytest
import tifffile

from _r128_helpers import (HOSTILE, dated, load, needs_tools, picture, profile, relation, run,
                           tag)

imagecodecs = pytest.importorskip("imagecodecs")
RE = ("--distance", "0", "--effort", "1", "--on-downgrade", "convert", "--on-regeneration",
      "convert", "--on-unknown", "convert", "--on-scan", "convert", "--no-preflight", "--sync",
      "--workers", "2")
DELETE = ("--delete-source", "--delete-confirm-off")
ENC = ("--mode", "8", "--distance", "0", "--effort", "1", "--no-preflight",
       "--delete-confirm-off", "--workers", "2")


class Case:
    """One photo, its master in the recompressor's own output folder, and a
    second JXL of it beside where the first one was. dated: a camera's photo (one
    without a time is asked for a proof first, 3.0.0-beta2)."""

    def __init__(self, tmp, kind, mode, dated_=True):
        self.tmp, self.mode = tmp, mode
        shot = (lambda p: tag(p, "-ExifIFD:DateTimeOriginal=2024:01:01 10:00:00",
                              "-ExifIFD:ExposureTime=1/125")) if dated_ else (lambda p: None)
        self.d = tmp / HOSTILE / "photos"
        self.d.mkdir(parents=True)
        self.out = (self.d / "JXL_recompressed" if mode == 3 else tmp / HOSTILE / "archive")
        png = kind.startswith("png")
        src = self.d / ("p.png" if png else "p.tif")
        if png:
            src.write_bytes(imagecodecs.png_encode(picture(1)))
            shot(src)
            self.go("jxl_jpeg_transcoder", self.d, "--mode", "8", "--force-convert", "--distance",
                    "0", "--delete-source", "--delete-confirm-off")
        else:
            self.tif(src, picture(1))
            shot(src)
            self.go("jxl_tiff_encoder", self.d, *ENC, "--delete-source")
        assert not src.exists()
        self.copy, self.master = self.d / "p.jxl", self.out / "p.jxl"
        if kind != "new_export_8bit":
            if png:
                self.go("jxl_jpeg_transcoder", self.d, "--mode", "8", "--from-jxl", "--format",
                        "png", "--force-convert", "--bit-depth", "8" if kind == "png8" else "16")
            else:
                self.go("jxl_tiff_decoder", self.d, "--mode", "8", *{
                    "depth8": ("--depth", "8"), "none": ("--none",),
                    "none8": ("--none", "--depth", "8")}.get(kind, ()))
        rc, out = self.recompress()
        assert rc == 0 and self.master.exists() and not self.copy.exists(), out[-3000:]
        self.levels = self.count()
        if kind == "new_export_8bit":
            self.tif(src, (picture(1) >> 8).astype(np.uint8))
            tag(src, "-XMP-dc:Title=new export")
            shot(src)
        elif kind == "retouched":
            with tifffile.TiffFile(src) as t:
                a, x = t.pages[0].asarray().copy(), bytes(t.pages[0].tags[700].value)
            a[10:20, 10:20] = 0
            tifffile.imwrite(src, a, photometric="rgb", metadata=None, software="Editor",
                             iccprofile=profile(), extratags=[(700, 1, len(x), x, True)])
            shot(src)
        dated(src, 5)
        if png:
            self.go("jxl_jpeg_transcoder", self.d, "--mode", "8", "--force-convert",
                    "--distance", "0")
        else:
            self.go("jxl_tiff_encoder", self.d, *ENC)
        assert self.copy.exists()
        dated(self.copy, 60)

    @staticmethod
    def tif(path, a):
        tifffile.imwrite(path, a, photometric="rgb", metadata=None, software="Capture One",
                         iccprofile=profile())

    def go(self, *args):
        rc, out = run(self.tmp, *args)
        assert rc == 0, out[-3000:]

    def recompress(self, *more, delete=True):
        where = [self.d] + ([] if self.mode == 3 else [self.out])
        return run(self.tmp, "jxl_recompressor", *where, "--mode", self.mode, *RE,
                   *(DELETE if delete else ()), *more)

    def count(self):
        """The different values in the master: 8 bits give at most 256."""
        return len(np.unique(imagecodecs.jpegxl_decode(self.master.read_bytes())))


@needs_tools
@pytest.mark.parametrize("mode", [2, 3])
@pytest.mark.parametrize("kind", ["depth8", "none", "none8", "png8"])
def test_a_smaller_copy_never_replaces_its_master(tmp_path, kind, mode):
    c = Case(tmp_path, kind, mode)
    before, copy = c.master.read_bytes(), c.copy.read_bytes()
    rc, out = c.recompress("--dry-run")
    assert "would REFUSE" in out and "smaller copy of the existing output" in out, out[-3000:]
    for more, delete in (((), True), ((), False), (("--no-overwrite-guard",), False),
                         (("--provenance", "content"), True), (("--overwrite",), False)):
        rc, out = c.recompress(*more, delete=delete)
        assert rc == 1 and "REFUSED" in out and "smaller copy" in out, (more, out[-3000:])
        assert c.master.read_bytes() == before and c.copy.read_bytes() == copy
    assert ("8 bits per sample, 16" in out) == (kind != "none")
    assert ("no colour profile" in out) == kind.startswith("none")


@needs_tools
@pytest.mark.parametrize("mode", [2, 3])
@pytest.mark.parametrize("kind", ["new_export_8bit", "retouched", "png16"])
def test_a_picture_of_its_own_replaces_it_as_before(tmp_path, kind, mode):
    """The user's own new 8-bit export; a full decode retouched at 16 bits; a
    16-bit PNG export."""
    c = Case(tmp_path, kind, mode)
    before = c.master.read_bytes()
    rc, out = c.recompress()
    assert rc == 0 and "REFUSED" not in out, out[-3000:]
    assert c.master.read_bytes() != before and not c.copy.exists()
    assert (c.count() <= 256) == (kind == "new_export_8bit")


@needs_tools
@pytest.mark.parametrize("kind", ["depth8", "png8", "retouched"])
def test_without_a_time_both_stay_and_a_smaller_copy_always(tmp_path, kind):
    """A run that deletes asks a photo without a time for a proof. Whoever says that the
    one that is there may go still never gets a smaller copy over its master."""
    c = Case(tmp_path, kind, 2, dated_=False)
    before, copy = c.master.read_bytes(), c.copy.read_bytes()
    for more in (("--dry-run",), ()):
        rc, out = c.recompress(*more)
        assert rc == (0 if more else 1) and "can be the only copy of its photo" in out, out[-3000:]
        assert c.master.read_bytes() == before and c.copy.read_bytes() == copy
    rc, out = c.recompress("--undated-other-scene", "replace")
    if kind == "retouched":
        assert rc == 0 and c.master.read_bytes() != before and not c.copy.exists(), out[-3000:]
    else:
        assert rc == 1 and "smaller copy" in out, out[-3000:]
        assert c.master.read_bytes() == before and c.copy.read_bytes() == copy


@needs_tools
def test_an_up_to_date_output_is_skipped_not_refused(tmp_path):
    """Only a pair the run would write is asked."""
    c = Case(tmp_path, "depth8", 2)
    dated(c.master, 300)
    before = c.master.read_bytes()
    rc, out = c.recompress()
    assert rc == 0 and "REFUSED" not in out, out[-3000:]
    assert c.master.read_bytes() == before and c.copy.exists()


def test_the_rule():
    why = load("jxl_recompressor")._holds_less_why
    master = {"depth": 16, "icc": True, "codesum": ["x"], "origin": "tiff16"}
    small = {"depth": 8, "icc": True, "codesum": ["x"], "origin": "tiff16"}
    assert "8 bits per sample, 16" in why(master, small)
    assert why({**master, "depth": 8}, small) is None
    assert why({k: v for k, v in master.items() if k != "depth"}, small)     # counts as 16
    assert why(master, {**small, "origin": "png16", "depth": None, "png_depth": 8})
    assert why({"png_depth": 8, "origin": "png16"}, {"png_depth": 8, "origin": "png16"}) is None
    for own in ("tiff8", "png8", "jpeg", "jxl-lossy", "png"):
        assert why(master, {**small, "origin": own}) is None, own
    # No origin: an integrity record tells a --none copy from an old master.
    bare = {"depth": 16, "codesum": ["x"]}
    assert why(master, bare) == "no colour profile"
    assert why({**master, "icc": None}, bare) is None
    assert why(master, {"depth": 16}) is None and why(master, {"depth": 8}) is None
    # An existing output that is a derivative; the same photo again.
    assert why({**master, "derived": "sRGB/d1e7"}, small) is None
    assert why(master, master) is None


@needs_tools
def test_the_marks_it_reads(tmp_path):
    """origin and png_depth, and 'depth' only from the mark of its own."""
    p = tmp_path / HOSTILE / "p.png"
    p.parent.mkdir()
    p.write_bytes(imagecodecs.png_encode((picture(1) >> 8).astype(np.uint8)))
    rc, out = run(tmp_path, "jxl_jpeg_transcoder", p.parent, "--mode", "8", "--force-convert",
                  "--distance", "0")
    assert rc == 0, out[-2000:]
    j = p.with_suffix(".jxl")
    info = load("jxl_recompressor")._read_source_markers_batch([j])[str(j)]
    assert info["origin"] == "png8"
    if any(t.startswith("jxlphoto-pngchunks:") for t in relation(j)):
        assert info["png_depth"] == 8
    assert "depth" not in info
