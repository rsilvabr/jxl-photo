"""Round 130 (2.31.3-dev4), #1129: another photo under the name of an existing
output, in the encoder's three siblings (the encoder:
test_crossfix_r130_same_name.py, with the names of the rows). The honest side
first; a copy follows its master."""
import pytest

from _r130_helpers import (A, B, DELETE, FAST, HOSTILE, OLD, dry_then_real, holds, load,
                           needs_tools, refused_photos, run, scene, set_date, tag, write_jpeg,
                           write_png, write_tiff)

TRANS, RECOMP, DEC, ENC = ("jxl_jpeg_transcoder", "jxl_recompressor", "jxl_tiff_decoder",
                           "jxl_tiff_encoder")
CONVERT = ("--mode", "8", "--sync", "--force-convert", "--distance", "0.1")
LOSSLESS = ("--mode", "8", "--sync", "--force-transcode")


def moment(path):
    return load("jxl_photo_common")._picture_moments(path)[0][0]


def retime(path, when, date=None):
    """The capture time changed in the file; `date` its new date, else kept."""
    tag(path, "-P", f"-ExifIFD:DateTimeOriginal={when}")
    if date is not None:
        set_date(path, date)


WRITE = {"jpg": write_jpeg, "png": write_png}


class Pic:
    """0001.jpg or .png in a hostile folder, its JXL beside it."""

    def __init__(self, tmp, kind, how=CONVERT, args=(), name=None, **more):
        self.tmp, self.dir, self.how, self.kind = tmp, tmp / HOSTILE / "a", how, kind
        self.src = self.dir / (name or f"0001.{kind}")
        self.jxl = self.dir / "0001.jxl"
        WRITE[kind](self.src, 1, **more)
        rc, out = run(tmp, TRANS, self.dir, *how, *args)
        assert rc == 0 and self.jxl.exists(), out[-3000:]

    def again(self, *args, how=None):
        rc, self.out = dry_then_real(self.tmp, TRANS, self.dir, *(how or self.how), *args)
        return rc

    def up_to_date(self):
        return "SKIP (" in self.out and not refused_photos(self.out)

    def refused(self, photo=1):
        assert "NOT ARCHIVED: 1" in self.out, self.out[-3000:]
        assert refused_photos(self.out) == [str(self.src)]
        assert self.src.exists() and holds(self.jxl) == photo
        return True


# ------------------------------------------------ JPEG and PNG to JXL

@needs_tools
@pytest.mark.parametrize("kind", ["jpg", "png"])
@pytest.mark.parametrize("taken", [A, None], ids=["camera", "no_time"])
def test_the_transcoder_s_honest_side(tmp_path, kind, taken):
    p = Pic(tmp_path, kind, taken=taken)
    assert p.again() == 0 and p.up_to_date() and "records another folder" not in p.out
    p.dir.rename(p.dir.with_name("b [2] 改名"))
    p.dir = p.dir.with_name("b [2] 改名")
    p.src, p.jxl = p.dir / p.src.name, p.dir / p.jxl.name
    assert p.again() == 0 and p.up_to_date() and "records another folder" in p.out
    if taken:                           # d2: the clock corrected, saved again
        retime(p.src, B, date=60)
        assert p.again("--no-overwrite-guard") == 0, p.out[-3000:]
        assert moment(p.jxl) == B


@needs_tools
@pytest.mark.parametrize("kind", ["jpg", "png"])
@pytest.mark.parametrize("date", [60, OLD + 9], ids=["c1_newer", "c2_older"])
def test_another_picture_at_the_path_of_a_converted_one(tmp_path, kind, date):
    p = Pic(tmp_path, kind, args=DELETE, taken=A)
    assert not p.src.exists()
    WRITE[kind](p.src, 2, taken=B, date=date)
    before = p.jxl.read_bytes()
    for how in (CONVERT, ("--mode", "8", "--force-convert", "--distance", "0.1", "--overwrite")):
        if date == 60 or how is CONVERT:
            assert p.again(*DELETE, how=how) == 1 and p.refused(), p.out[-3000:]
            assert p.jxl.read_bytes() == before


@needs_tools
def test_a_clock_corrected_with_the_old_date_in_a_jpeg(tmp_path):
    p = Pic(tmp_path, "jpg", taken=A)
    retime(p.src, B)
    assert p.again() == 1 and p.refused()
    assert "its time changed in the JPEG or PNG: run that file alone with --overwrite" in p.out
    over = ("--mode", "8", "--force-convert", "--distance", "0.1", "--overwrite")
    assert p.again(how=over) == 0 and moment(p.jxl) == B, p.out[-3000:]
    assert p.again() == 0 and p.up_to_date()


@needs_tools
@pytest.mark.parametrize("how", [LOSSLESS, CONVERT], ids=["lossless", "converted"])
@pytest.mark.parametrize("names", [("0001.jpeg", "0001.jpg"), ("0001.jpg", "0001.jpeg"),
                                   ("0001.JPG", "0001.jpg")], ids="_to_".join)
def test_a_renamed_ending_is_no_other_kind(tmp_path, names, how):
    p = Pic(tmp_path, "jpg", how=how, name=names[0], taken=A)
    p.src.rename(p.dir / "x.tmp")
    p.src = p.dir / names[1]
    (p.dir / "x.tmp").rename(p.src)
    assert p.again() == 0 and p.up_to_date(), p.out[-3000:]


@needs_tools
@pytest.mark.parametrize("how", [LOSSLESS, CONVERT], ids=["lossless", "converted"])
def test_h1_the_jxl_of_a_tiff_beside_its_jpeg(tmp_path, how):
    """The same shot in both: the JXL is the TIFF's, the JPEG has none."""
    d = tmp_path / HOSTILE / "a"
    write_tiff(d / "0001.tif", 1, taken=A)
    assert run(tmp_path, ENC, d, "--mode", "8", *FAST)[0] == 0
    write_jpeg(d / "0001.jpg", 1, taken=A)
    rc, out = dry_then_real(tmp_path, TRANS, d, *how)
    assert rc == 1 and "made from 0001.tif" in out, out[-3000:]
    assert refused_photos(out) == [str(d / "0001.jpg")]


@needs_tools
@pytest.mark.parametrize("first", ["archive", "converted"])
def test_h1_the_jxl_of_a_jpeg_beside_a_png(tmp_path, first):
    p = Pic(tmp_path, "jpg", how=LOSSLESS if first == "archive" else CONVERT, taken=A)
    png = write_png(p.dir / "0001.png", 1, taken=A)
    rc, out = dry_then_real(tmp_path, TRANS, png, "--mode", "0", *CONVERT[2:])
    assert rc == 1 and refused_photos(out) == [str(png)], out[-3000:]
    assert ("lossless JPEG archive" if first == "archive" else "made from 0001.jpg") in out


@needs_tools
def test_a_jpeg_s_own_archive_is_its_jxl_for_a_converting_run(tmp_path):
    p = Pic(tmp_path, "jpg", how=LOSSLESS, taken=A)
    assert p.again(how=CONVERT) == 0 and p.up_to_date(), p.out[-3000:]


@needs_tools
@pytest.mark.parametrize("kind", ["jpg", "png"])
def test_c3_a_scan_without_a_time(tmp_path, kind):
    """A proof, in a run that deletes; and in one without a delete too, since a JXL
    remembers that its original was deleted (3.0.0-beta2)."""
    p = Pic(tmp_path, kind, args=DELETE)
    WRITE[kind](p.src, 2, date=60)
    assert p.again(*DELETE) == 1 and p.refused() and "neither names a capture time" in p.out
    assert p.again() == 1 and p.refused()
    assert p.again("--undated-other-scene", "replace") == 0 and holds(p.jxl) == 2
    WRITE[kind](p.src, 2, date=120)
    assert p.again(*DELETE) == 0 and not p.src.exists(), p.out[-3000:]


# ------------------------------------------------ the lossless archive

@needs_tools
def test_the_lossless_archive(tmp_path):
    """c2: said now. c1: the checksum guard refused it already, an error."""
    p = Pic(tmp_path, "jpg", how=LOSSLESS, args=DELETE, taken=A)
    write_jpeg(p.src, 2, taken=B)
    assert p.again(*DELETE) == 1 and p.refused()
    assert "move that JXL to another folder and run again" in p.out
    before = p.jxl.read_bytes()
    set_date(p.src, 60)
    rc, out = run(tmp_path, TRANS, p.dir, *LOSSLESS, *DELETE)
    assert rc == 1 and "REFUSING 1" in out and p.jxl.read_bytes() == before, out[-3000:]
    p.jxl.rename(p.dir / "old.jxl")             # the way out it names
    assert run(tmp_path, TRANS, p.src, "--mode", "0", "--sync", "--force-transcode")[0] == 0


# ------------------------------------------------ JXL to JPEG and PNG

@needs_tools
@pytest.mark.parametrize("fmt", ["jpeg", "png"])
def test_an_export_follows_its_master(tmp_path, fmt):
    """Up to date by its date but of another time: said. Newer: made again,
    whatever the picture (a copy)."""
    d, out_dir = tmp_path / HOSTILE / "m", tmp_path / HOSTILE / "out"
    write_tiff(d / "0001.tif", 1, taken=A)
    assert run(tmp_path, ENC, d, "--mode", "8", *FAST, *DELETE)[0] == 0
    go = (d, out_dir, "--mode", "2", "--sync", "--force-convert", "--decode", "--format", fmt)
    assert dry_then_real(tmp_path, TRANS, *go)[0] == 0
    (out,) = [p for p in out_dir.iterdir() if p.stem == "0001"]
    assert moment(out) == A
    assert dry_then_real(tmp_path, TRANS, *go)[0] == 0
    retime(d / "0001.jxl", B)
    set_date(d / "0001.jxl", OLD)
    rc, text = dry_then_real(tmp_path, TRANS, *go)
    assert rc == 1 and refused_photos(text) == [str(d / "0001.jxl")], text[-3000:]
    assert "a copy follows its master. To make it again" in text and "run that JXL alone" in text
    assert dry_then_real(tmp_path, TRANS, *[a for a in go if a != "--sync"], "--overwrite")[0] == 0
    assert moment(out) == B
    write_tiff(d / "s" / "0001.tif", 2, taken=A)
    assert run(tmp_path, ENC, d / "s", "--mode", "8", *FAST)[0] == 0
    (d / "s" / "0001.jxl").replace(d / "0001.jxl")
    set_date(d / "0001.jxl", 60)
    assert run(tmp_path, TRANS, d / "0001.jxl", out_dir, "--mode", "0", "--sync",
               "--force-convert", "--decode", "--format", fmt, "--no-overwrite-guard")[0] == 0
    assert holds(out) == 2


# ------------------------------------------------ the recompressor

def _masters(tmp, n=1, taken=A, date=0):
    """0001.jxl of photo n in the folder of masters, its TIFF gone."""
    d = tmp / HOSTILE / "m"
    write_tiff(tmp / HOSTILE / "t" / "0001.tif", n, taken=taken, date=OLD)
    rc, out = run(tmp, ENC, tmp / HOSTILE / "t", d, "--mode", "2", "--distance", "0.1",
                  "--overwrite", "--no-overwrite-guard", *FAST)
    if rc:                              # another photo at that name: moved in by hand
        (d / "0001.jxl").unlink()
        rc, out = run(tmp, ENC, tmp / HOSTILE / "t", d, "--mode", "2", "--distance", "0.1", *FAST)
    assert rc == 0, out[-3000:]
    set_date(d / "0001.jxl", date)
    return d


@needs_tools
@pytest.mark.parametrize("deleting", [False, True], ids=["set_aside", "deleting"])
def test_the_recompressor(tmp_path, deleting):
    d, out = _masters(tmp_path, date=-900), tmp_path / HOSTILE / "small"
    go = (d, out, "--mode", "2", "--sync", "--distance", "1", "--effort", "1", "--no-preflight")
    go += DELETE if deleting else ()
    assert dry_then_real(tmp_path, RECOMP, *go)[0] == 0
    small = out / "0001.jxl"
    set_date(small, -600)
    if not deleting:
        assert dry_then_real(tmp_path, RECOMP, *go)[0] == 0
        retime(d / "0001.jxl", B, date=0)                   # d2: goes on
        assert dry_then_real(tmp_path, RECOMP, *go)[0] == 0 and moment(small) == B
        set_date(small, -600)
        retime(d / "0001.jxl", A, date=-900)                # d3: said
        rc, text = dry_then_real(tmp_path, RECOMP, *go)
        assert rc == 1 and refused_photos(text) == [str(d / "0001.jxl")], text[-3000:]
        retime(d / "0001.jxl", B, date=-900)
    before = small.read_bytes()
    for date in (0, -900):                                  # c1, c2
        _masters(tmp_path, 2, "2020:02:02 02:02:02", date)
        rc, text = dry_then_real(tmp_path, RECOMP, *go)
        assert rc == 1 and refused_photos(text) == [str(d / "0001.jxl")], text[-3000:]
        assert small.read_bytes() == before and (d / "0001.jxl").exists()
        assert ("show another scene" in text) == (date == 0)


@needs_tools
def test_a_derivative_follows_its_master(tmp_path):
    d, out = _masters(tmp_path, date=-900), tmp_path / HOSTILE / "srgb"
    go = (d, out, "--mode", "2", "--sync", "--output-icc", "srgb", "--distance", "1", "--effort",
          "1", "--no-preflight", "--no-overwrite-guard")
    assert dry_then_real(tmp_path, RECOMP, *go)[0] == 0
    small = out / "0001.jxl"
    set_date(small, -600)
    assert dry_then_real(tmp_path, RECOMP, *go)[0] == 0
    _masters(tmp_path, 2, B, -900)                          # older: said
    rc, text = dry_then_real(tmp_path, RECOMP, *go)
    assert rc == 1 and refused_photos(text) == [str(d / "0001.jxl")], text[-3000:]
    assert "a copy follows its master" in text and holds(small) == 1
    set_date(d / "0001.jxl", 0)                             # newer: made again
    assert dry_then_real(tmp_path, RECOMP, *go)[0] == 0
    assert holds(small) == 2 and moment(small) == B


# ------------------------------------------------ the decoder

@needs_tools
@pytest.mark.parametrize("date", [60, OLD], ids=["c1_newer", "c2_older"])
def test_the_decoder(tmp_path, date):
    d = _masters(tmp_path)
    go = (d, "--mode", "8", "--sync", "--no-preview")
    assert dry_then_real(tmp_path, DEC, *go)[0] == 0
    t = d / "0001.tif"
    assert dry_then_real(tmp_path, DEC, *go)[0] == 0 and holds(t) == 1
    retime(d / "0001.jxl", B, date=60)                      # d2: goes on
    set_date(t, -60)
    assert dry_then_real(tmp_path, DEC, *go)[0] == 0 and moment(t) == B
    before = t.read_bytes()
    _masters(tmp_path, 2, "2020:02:02 02:02:02", date)
    for args in (go, (d, "--mode", "8", "--no-preview", "--overwrite")):
        if date == 60 or args is go:
            rc, text = dry_then_real(tmp_path, DEC, *args)
            assert rc == 1 and "NOT DECODED: 1" in text, text[-3000:]
            assert refused_photos(text) == [str(d / "0001.jxl")]
            assert t.read_bytes() == before and (d / "0001.jxl").exists()


@needs_tools
def test_c3_the_decoder_and_the_recompressor(tmp_path):
    """Two masters without a time, one after the other at one path."""
    d, small = _masters(tmp_path, taken=None), tmp_path / HOSTILE / "small"
    dec = (d, "--mode", "8", "--sync", "--no-preview")
    rec = (d, small, "--mode", "2", "--sync", "--distance", "1", "--effort", "1",
           "--no-preflight")
    assert run(tmp_path, RECOMP, *rec)[0] == 0 and run(tmp_path, DEC, *dec, *DELETE)[0] == 0
    assert not (d / "0001.jxl").exists()
    _masters(tmp_path, 2, None, 60)
    for script, args, out in ((DEC, dec, d / "0001.tif"), (RECOMP, rec, small / "0001.jxl")):
        rc, text = dry_then_real(tmp_path, script, *args, *DELETE)
        assert rc == 1 and refused_photos(text) == [str(d / "0001.jxl")], text[-3000:]
        assert holds(out) == 1 and (d / "0001.jxl").exists()
        assert dry_then_real(tmp_path, script, *args)[0] == 0 and holds(out) == 2


@needs_tools
def test_an_original_tiff_beside_its_jxl_as_before(tmp_path):
    """A TIFF this tool did not write, its time corrected since: the refusal
    it has always had, exit 0; with --overwrite the pictures decide."""
    d = _masters(tmp_path)
    t = write_tiff(d / "0001.tif", 1, taken=B, date=60)
    rc, out = dry_then_real(tmp_path, DEC, d, "--mode", "8", "--sync")
    assert rc == 0 and "original TIFFs without this tool's marker" in out, out[-3000:]
    over = (d, "--mode", "8", "--overwrite", "--no-preview")
    write_tiff(t, scene(2), taken=B, date=60)
    assert dry_then_real(tmp_path, DEC, *over)[0] == 1 and holds(t) == 2
    write_tiff(t, scene(1) ** 1.5, taken=B, date=60)
    assert dry_then_real(tmp_path, DEC, *over)[0] == 0 and moment(t) == A
