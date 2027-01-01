"""Round 130 (2.31.3-dev4), #1128: another photo under the name of an existing
JXL is neither "up to date" nor written over when its capture time says so
(the encoder; its siblings are in test_crossfix_r130_same_name_others.py).
Until now the name and the date decided: rolls that start again at 0001, a
second body, a counter past 9999.

The honest side comes first: everything a photographer does to his own photos
must end as before. The names a1 to h2 are the rows of the round's plan."""
import os
import struct

import numpy as np
import pytest
import tifffile

from _r130_helpers import (A, B, DELETE, FAST, HOSTILE, OLD, dry_then_real, holds, load,
                           needs_tools, refused_photos, relation, run, scene, set_date, tag,
                           write_jpeg, write_tiff)

SYNC = ("--mode", "8", "--sync", "--distance", "0.1")
ELSEWHERE = "have an up-to-date JXL that records another folder"
REFUSED = "NOT ARCHIVED: "


def encode(tmp, *args):
    return dry_then_real(tmp, "jxl_tiff_encoder", *args, *FAST)


class Folder:
    """One TIFF 0001.tif in a hostile folder, archived in place."""

    def __init__(self, tmp, args=(), name="0001.tif", **how):
        self.tmp, self.dir, self.name = tmp, tmp / HOSTILE / "a", name
        write_tiff(self.tif, 1, **how)
        rc, self.out = run(tmp, "jxl_tiff_encoder", self.dir, *SYNC, *args, *FAST)
        assert rc == 0, self.out[-3000:]

    @property
    def tif(self):
        return self.dir / self.name

    @property
    def jxl(self):
        return self.dir / "0001.jxl"

    def rename(self):
        new = self.dir.with_name("b [2] 改名")
        self.dir.rename(new)
        self.dir = new

    def sync(self, *args, base=SYNC):
        rc, self.out = encode(self.tmp, self.dir, *base, *args)
        return rc

    def skipped(self):
        """Up to date, nothing said but the line about another folder."""
        return "SKIP (" in self.out and REFUSED not in self.out and not refused_photos(self.out)

    def refused(self, photo=1):
        assert REFUSED in self.out, self.out[-3000:]
        assert refused_photos(self.out) == [str(self.tif)]
        assert "0 errors" in self.out and "until one of the two is moved" in self.out
        assert self.tif.exists() and holds(self.jxl) == photo
        return True


# ------------------------------------------------ the honest side

@needs_tools
@pytest.mark.parametrize("taken", [A, None], ids=["camera", "scan"])
def test_a1_a2_nothing_happened(tmp_path, taken):
    f = Folder(tmp_path, taken=taken)
    before = f.jxl.read_bytes()
    assert f.sync() == 0 and f.skipped(), f.out[-3000:]
    assert ELSEWHERE not in f.out and f.jxl.read_bytes() == before


@needs_tools
@pytest.mark.parametrize("taken", [A, None], ids=["camera", "scan"])
@pytest.mark.parametrize("since", ["as_it_was", "rewritten_with_its_old_date"])
def test_b1_b2_b3_a_renamed_folder(tmp_path, taken, since):
    f = Folder(tmp_path, taken=taken)
    f.rename()
    if since != "as_it_was":
        write_tiff(f.tif, 1, taken=taken, compression="zlib")
        tag(f.tif, "-P", "-XMP-dc:Title=x")
    assert f.sync() == 0 and f.skipped(), f.out[-3000:]
    assert f.out.count(ELSEWHERE) == 1 and "1 TIFF(s) " + ELSEWHERE in f.out
    assert "--restamp-moved" in f.out
    if since == "as_it_was":                    # what the line says: that settles it
        assert run(tmp_path, "jxl_tiff_encoder", f.dir, "--mode", "8", "--restamp-moved")[0] == 0
        assert f.sync() == 0 and f.skipped() and ELSEWHERE not in f.out


@needs_tools
@pytest.mark.skipif(os.name != "nt", reason="drive letters")
def test_b4_another_drive_letter(tmp_path):
    f = Folder(tmp_path, taken=A)
    com, b = load("jxl_photo_common"), f.jxl.read_bytes()
    at = b.index(b"jxlphoto-src:") + 13
    f.jxl.write_bytes(b[:at] + com._source_path_id("Q" + str(f.tif)[1:]).encode() + b[at + 16:])
    assert f.sync() == 0 and f.skipped() and ELSEWHERE not in f.out, f.out[-3000:]


HONEST = {
    "a_new_export": lambda a: a ** .6 * .9,
    "black_and_white": lambda a: np.repeat(a.mean(-1, keepdims=True), 3, -1),
    "cropped": lambda a: a[20:, 30:],
    "half_the_size": lambda a: a[::2, ::2],
}


@needs_tools
@pytest.mark.parametrize("taken", [A, None], ids=["camera", "scan"])
@pytest.mark.parametrize("edit", sorted(HONEST))
def test_d1_the_same_photo_exported_again(tmp_path, edit, taken):
    f = Folder(tmp_path, taken=taken)
    write_tiff(f.tif, HONEST[edit](scene(1)), taken=taken, date=60)
    assert f.sync() == 0 and "OVERWRITE" in f.out, f.out[-3000:]


@needs_tools
@pytest.mark.parametrize("edit", ["none", "a_new_export", "black_and_white", "half_the_size"])
def test_d2_the_clock_corrected_and_exported_again(tmp_path, edit):
    f = Folder(tmp_path, taken=A)
    write_tiff(f.tif, HONEST.get(edit, lambda a: a)(scene(1)), taken=B, date=60)
    assert f.sync(*DELETE) == 0, f.out[-3000:]
    assert "OVERWRITE" in f.out and not f.tif.exists()
    assert load("jxl_photo_common")._jxl_says(f.jxl).moment == (B, None)


@needs_tools
def test_d4_a_time_added_to_a_scan(tmp_path):
    f = Folder(tmp_path)
    write_tiff(f.tif, 1, taken=B)
    assert f.sync() == 0 and f.skipped()


@needs_tools
def test_g1_an_old_jxl_without_a_record(tmp_path):
    f = Folder(tmp_path, taken=A)
    tag(f.jxl, "-XMP-dc:Relation=")
    set_date(f.jxl, 0)
    f.rename()
    assert f.sync() == 0 and f.skipped() and ELSEWHERE not in f.out


@needs_tools
@pytest.mark.parametrize("names", [("0001.tiff", "0001.tif"), ("0001.tif", "0001.tiff"),
                                   ("0001.TIF", "0001.tif"), ("0001.TIFF", "0001.tif")],
                         ids="_to_".join)
def test_h1_a_renamed_ending_is_no_other_kind(tmp_path, names):
    """A batch rename of a library's endings: as before, whatever the case."""
    f = Folder(tmp_path, taken=A, name=names[0])
    f.tif.rename(f.dir / "0001.tmp")
    f.name = names[1]
    (f.dir / "0001.tmp").rename(f.tif)
    assert f.sync() == 0 and f.skipped(), f.out[-3000:]


@needs_tools
def test_a_tiff_of_two_pages_whose_times_differ(tmp_path):
    """Whichever page's EXIF an old version gave a JXL, it is this photo's."""
    d = tmp_path / HOSTILE / "a"
    d.mkdir(parents=True)
    com = load("jxl_photo_common")
    with tifffile.TiffWriter(str(d / "two.tif")) as w:
        for n in (1, 2):
            w.write(np.round(scene(n) * 65535).astype(np.uint16), photometric="rgb",
                    metadata=None)
    for p, when in enumerate((A, B)):
        com._tiff_patch_page(str(d / "two.tif"), p,
                             subdirs={"ExifIFD": {36867: (2, 20, when.encode() + b"\0")},
                                      "GPS": {}, "Interop": {}}, src_bo="<")
    set_date(d / "two.tif", OLD)
    assert com._picture_moments(d / "two.tif") == [(A, None), (B, None)]
    rc, out = encode(tmp_path, d, *SYNC)
    assert rc == 0, out[-3000:]
    j0, j1 = d / "two.jxl", d / "two_page1.jxl"
    assert com._jxl_says(j1).moment == (B, None)
    tag(j0, f"-ExifIFD:DateTimeOriginal={B}")       # what an old version could write
    set_date(j0, 0)
    rc, out = encode(tmp_path, d, *SYNC)
    assert rc == 0 and REFUSED not in out, out[-3000:]
    # The JXL of another photo at the name of the second page.
    write_tiff(d / "sub" / "two_page1.tif", 3, taken="2020:02:02 02:02:02")
    assert run(tmp_path, "jxl_tiff_encoder", d / "sub", *SYNC, *FAST)[0] == 0
    os.replace(d / "sub" / "two_page1.jxl", j1)
    (d / "sub" / "two_page1.tif").unlink()
    rc, out = encode(tmp_path, d, *SYNC)
    assert rc == 1 and REFUSED in out and "two_page1.jxl" in out, out[-3000:]


# ------------------------------------------------ another photo

ALL_FLAGS = {"sync": SYNC, "no_flag": ("--mode", "8"), "overwrite": ("--mode", "8", "--overwrite"),
             "guard_off": SYNC + ("--no-overwrite-guard",),
             "overwrite_guard_off": ("--mode", "8", "--overwrite", "--no-overwrite-guard")}


@needs_tools
@pytest.mark.parametrize("flags", sorted(ALL_FLAGS))
@pytest.mark.parametrize("date", [60, OLD + 9], ids=["c1_newer", "c2_older"])
def test_c1_c2_another_photo_at_the_same_path(tmp_path, date, flags):
    """The first TIFF is gone, its JXL is the only copy."""
    f = Folder(tmp_path, taken=A, args=DELETE)
    assert not f.tif.exists()
    before = f.jxl.read_bytes()
    write_tiff(f.tif, 2, taken=B, date=date)
    write_tiff(f.dir / "0002.tif", 3, taken=B)          # the others go on
    deleting = DELETE if "guard_off" not in flags else ()    # refused together (exit 2)
    assert f.sync(*deleting, base=ALL_FLAGS[flags]) == 1, f.out[-3000:]
    assert f.refused() and f.jxl.read_bytes() == before
    assert holds(f.dir / "0002.jxl") == 3 and (f.dir / "0002.tif").exists() == (not deleting)
    if date == 60 and flags in ("sync", "overwrite"):
        assert "show another scene" in f.out


@needs_tools
def test_c2_with_delete_skipped(tmp_path):
    f = Folder(tmp_path, taken=A, args=DELETE)
    write_tiff(f.tif, 2, taken=B, date=OLD + 9)
    assert f.sync(*DELETE, "--delete-skipped") == 1 and f.refused()


@needs_tools
def test_c3_another_scan_at_the_path_of_a_deleted_one(tmp_path):
    """No time on either side. A run that deletes asks for a proof: the JXL can
    be the only copy. So does one without a delete, for the JXL remembers (3.0.0-beta2;
    until then this very sync wrote over it)."""
    f = Folder(tmp_path, args=DELETE)
    before = f.jxl.read_bytes()
    write_tiff(f.tif, 2, date=60)
    assert f.sync(*DELETE) == 1 and f.refused() and f.jxl.read_bytes() == before
    assert "neither names a capture time; the JXL there was made by a run that deletes its " \
           "originals, and the file that is there can be the only copy of its photo, and neither " \
           "its bytes nor its picture are what that file was made from" in f.out
    assert f.sync() == 1 and f.refused() and f.jxl.read_bytes() == before
    assert f.sync("--undated-other-scene", "replace") == 0 and holds(f.jxl) == 2, f.out[-3000:]


@needs_tools
@pytest.mark.parametrize("edit", ["none", "a_new_export", "black_and_white", "half_the_size",
                                  "scanned_again"])
def test_c3_the_same_scan_again(tmp_path, edit):
    """The same scan in a new file goes through and its TIFF is deleted. A new
    version of it did too, until 3.0.0-beta1: it is only like the old one, as the scan
    of another photo with the same film edge is. Named now; the way out is said."""
    f = Folder(tmp_path)
    again = {"none": lambda a: a, "scanned_again": lambda a: np.clip(np.roll(
        a, 1, 1) * 1.05 + np.random.default_rng(9).normal(0, .004, a.shape), 0, 1)}
    write_tiff(f.tif, {**HONEST, **again}[edit](scene(1)), date=60, compression="zlib")
    if edit != "none":
        before = f.jxl.read_bytes()
        assert f.sync(*DELETE) == 1 and f.refused() and f.jxl.read_bytes() == before
        assert "or this one edited, cropped" in f.out and "move that JXL to another folder" in f.out
        f.jxl.rename(f.dir / "old.jxl")
        assert f.sync(*DELETE) == 0 and not f.tif.exists()
        return
    assert f.sync(*DELETE) == 0, f.out[-3000:]
    assert "OVERWRITE" in f.out and not f.tif.exists()


@needs_tools
def test_c3_a_scan_cropped_since(tmp_path):
    """Refused in a run that deletes (the way out: move the old JXL away)."""
    f = Folder(tmp_path)
    write_tiff(f.tif, scene(1)[40:, 30:], date=60)
    assert f.sync(*DELETE) == 1 and f.refused() and "this one edited, cropped" in f.out
    f.jxl.rename(f.dir / "old.jxl")
    assert f.sync(*DELETE) == 0 and not f.tif.exists()


def _damage(jxl):
    """Its picture data changed: djxl refuses it, its boxes are whole."""
    b = bytearray(jxl.read_bytes())
    at = b.rindex(b"jxlc") if b"jxlc" in b else b.rindex(b"jxlp")
    b[at + 40:at + 400] = b"\x55" * 360
    jxl.write_bytes(bytes(b))
    return bytes(b)


def _grain(seed, level=.5):
    """An empty frame: nothing but grain."""
    return np.clip(level + np.random.default_rng(seed).normal(0, .003, (160, 240, 3)), 0, 1)


@needs_tools
def test_c3_what_cannot_be_told_is_named(tmp_path):
    """Two frames with nothing in them, and an old JXL nobody can decode: no
    certain answer. Until 3.0.0-beta1 they went on ("..._goes_on"); what cannot be
    told is no proof."""
    d = tmp_path / HOSTILE / "a"
    for name in ("grain", "flat", "broken", "loss"):
        write_tiff(d / f"{name}.tif", scene(1) if name in ("broken", "loss") else _grain(1))
    assert run(tmp_path, "jxl_tiff_encoder", d, *SYNC, *DELETE, *FAST)[0] == 0
    assert not list(d.glob("*.tif"))
    _damage(d / "broken.jxl")
    write_tiff(d / "grain.tif", _grain(2, .6), date=60)
    write_tiff(d / "flat.tif", np.full((160, 240, 3), .3), date=60)
    write_tiff(d / "loss.tif", _grain(3), date=60)
    write_tiff(d / "broken.tif", 2, date=60)
    rc, out = encode(tmp_path, d, *SYNC, *DELETE)
    names = ["broken.tif", "flat.tif", "grain.tif", "loss.tif"]
    assert rc == 1 and refused_photos(out) == [str(d / n) for n in names], out[-3000:]
    assert sorted(p.name for p in d.glob("*.tif")) == names
    assert "nothing proves that the two hold one photo (djxl" in out


@needs_tools
def test_c3_a_file_of_another_path_is_the_guard_s_as_before(tmp_path):
    """A run that deletes: refused by its record, in the words it had."""
    lib, out = tmp_path / HOSTILE / "lib", tmp_path / HOSTILE / "all"
    write_tiff(lib / "roll A" / "0001.tif", 1)
    write_tiff(lib / "roll B" / "0001.tif", 2, date=60)
    go = ("--mode", "2", "--sync", *DELETE)
    assert encode(tmp_path, lib / "roll A", out, *go)[0] == 0
    rc, text = run(tmp_path, "jxl_tiff_encoder", lib / "roll B", out, *go, *FAST)
    assert rc == 1 and "REFUSING 1 file(s)" in text and REFUSED not in text, text[-3000:]
    assert "comparing the pictures" not in text
    assert holds(out / "0001.jxl") == 1 and (lib / "roll B" / "0001.tif").exists()


@needs_tools
def test_c4_a_scan_without_a_time_is_open(tmp_path):
    """Nothing in the file tells the two scans apart: as before (documented),
    and the TIFF is still there, also for --delete-skipped."""
    f = Folder(tmp_path, args=DELETE)
    write_tiff(f.tif, 2, date=OLD + 9)
    assert f.sync(*DELETE, "--delete-skipped") == 0 and f.skipped()
    assert f.tif.exists()


@needs_tools
def test_c1_the_fraction_of_a_second(tmp_path):
    f = Folder(tmp_path, taken=A, sub="14", args=DELETE)
    write_tiff(f.tif, 2, taken=A, sub="87", date=60)
    assert f.sync(*DELETE) == 1 and f.refused() and A + ".87" in f.out


CLOCK = "The same photo, its time changed in the TIFF: run that TIFF alone with --overwrite"


@needs_tools
def test_d3_d5_the_clock_corrected_with_the_old_date(tmp_path):
    """The JXL lacks the new time: said, and --overwrite alone takes it in."""
    f = Folder(tmp_path, taken=A)
    write_tiff(f.tif, 1, taken=B)
    assert f.sync() == 1 and f.refused() and CLOCK in f.out
    assert f.sync(base=("--mode", "8", "--overwrite")) == 0, f.out[-3000:]
    assert load("jxl_photo_common")._jxl_says(f.jxl).moment == (B, None)
    assert f.sync() == 0 and f.skipped()


@needs_tools
def test_d3_the_clock_corrected_in_the_jxl(tmp_path):
    """Which side is right nobody can tell: both ways out are named, and the
    one for this case settles it."""
    f = Folder(tmp_path, taken=A)
    tag(f.jxl, f"-ExifIFD:DateTimeOriginal={B}")
    set_date(f.jxl, 0)
    assert f.sync() == 1 and f.refused()
    assert "the time of one of the two was changed since" in f.out and CLOCK in f.out
    assert "Changed in the JXL: change it in the TIFF too (--overwrite would put the old time " \
           "back)" in f.out
    tag(f.tif, "-P", f"-ExifIFD:DateTimeOriginal={B}")
    assert f.sync() == 0 and f.skipped()


@needs_tools
def test_d6_the_clock_corrected_and_cropped(tmp_path):
    """Refused, the way out is to move the old JXL away."""
    f = Folder(tmp_path, taken=A)
    write_tiff(f.tif, scene(1)[40:, 30:], taken=B, date=60)
    assert f.sync() == 1 and f.refused()
    assert "have another shape" in f.out and "move that JXL" in f.out and CLOCK not in f.out
    f.jxl.rename(f.dir / "old.jxl")
    assert f.sync() == 0


@needs_tools
@pytest.mark.parametrize("times", [(A, B), (None, None), (A, A)],
                         ids=["other_times", "no_time", "the_same_time"])
def test_e1_two_rolls_into_one_folder(tmp_path, times):
    """Without two different times too, since 3.0.0-beta2 (until then "up to date",
    exit 0): the bytes tell (test_b2_whose_output.py)."""
    lib, out = tmp_path / HOSTILE / "lib", tmp_path / HOSTILE / "all"
    write_tiff(lib / "roll A" / "0001.tif", 1, taken=times[0])
    write_tiff(lib / "roll B" / "0001.tif", 2, taken=times[1])
    write_tiff(lib / "roll B" / "0002.tif", 3, taken=times[1])
    go = ("--mode", "2", "--sync")
    assert encode(tmp_path, lib / "roll A", out, *go)[0] == 0
    rc, text = encode(tmp_path, lib / "roll B", out, *go)
    assert rc == 1, text[-3000:]
    assert refused_photos(text) == [str(lib / "roll B" / "0001.tif")]
    assert ELSEWHERE not in text
    assert holds(out / "0001.jxl") == 1 and holds(out / "0002.jxl") == 3
    assert encode(tmp_path, lib / "roll A", out, *go)[0] == 0
    rc, text = encode(tmp_path, lib / "roll B", out, *go, "--no-overwrite-guard")
    assert rc == 1 and holds(out / "0001.jxl") == 1


@needs_tools
@pytest.mark.parametrize("times", [(A, B), (None, None)], ids=["other_times", "no_time"])
def test_e2_the_second_roll_newer_and_the_guard_off(tmp_path, times):
    lib, out = tmp_path / HOSTILE / "lib", tmp_path / HOSTILE / "all"
    write_tiff(lib / "roll A" / "0001.tif", 1, taken=times[0])
    write_tiff(lib / "roll B" / "0001.tif", 2, taken=times[1], date=60)
    go = ("--mode", "2", "--sync", "--no-overwrite-guard")
    assert encode(tmp_path, lib / "roll A", out, *go)[0] == 0
    rc, text = encode(tmp_path, lib / "roll B", out, *go)
    if times[0]:
        assert rc == 1 and holds(out / "0001.jxl") == 1
    else:                                       # the guard was switched off: as before
        assert rc == 0 and "overwrite guard off" in text and holds(out / "0001.jxl") == 2


@needs_tools
def test_f1_two_recipes_of_one_shot(tmp_path):
    """The same time: until 3.0.0-beta1 up to date, exit 0, and the second recipe in no
    JXL. Named now."""
    ex = tmp_path / HOSTILE / "trip" / "_EXPORT"
    write_tiff(ex / "Colour" / "DSC_0412.tif", 1, taken=A)
    write_tiff(ex / "BW" / "DSC_0412.tif", 1.0 - scene(1) ** 2, taken=A)
    go = (tmp_path / HOSTILE, "--mode", "7", "--sync", "--export-subfolder")
    assert encode(tmp_path, *go, "Colour")[0] == 0
    rc, out = encode(tmp_path, *go, "BW")
    assert rc == 1 and refused_photos(out) == [str(ex / "BW" / "DSC_0412.tif")], out[-3000:]


@needs_tools
@pytest.mark.parametrize("how", ["archive", "converted"])
@pytest.mark.parametrize("ending", ["jpg", "JPEG"])
def test_h1_the_jxl_of_a_jpeg_beside_the_tiff(tmp_path, how, ending):
    """The same shot as TIFF and JPEG in one folder: the JXL is the JPEG's."""
    d = tmp_path / HOSTILE / "a"
    write_jpeg(d / f"0001.{ending}", 1, taken=A)
    args = ("--force-convert", "--distance", "0.1") if how == "converted" else ()
    rc, out = run(tmp_path, "jxl_jpeg_transcoder", d, "--mode", "8", "--sync", *args)
    assert rc == 0 and (d / "0001.jxl").exists(), out[-3000:]
    write_tiff(d / "0001.tif", 1, taken=A)
    rc, out = encode(tmp_path, d, *SYNC)
    assert rc == 1 and REFUSED in out and (d / "0001.tif").exists(), out[-3000:]
    assert ("lossless JPEG archive" if how == "archive"
            else f"made from 0001.{ending.lower()}") in out


@needs_tools
def test_h2_a_jxl_that_cannot_be_decoded(tmp_path):
    f = Folder(tmp_path, taken=A)
    b = _damage(f.jxl)
    write_tiff(f.tif, 2, taken=B, date=60)
    assert f.sync() == 1 and "could not be compared" in f.out, f.out[-3000:]
    assert f.jxl.read_bytes() == b and f.tif.exists()


# ------------------------------------------------ what is no witness, and the rest

@needs_tools
@pytest.mark.parametrize("taken", ["    :  :     :  :  ", "0000:00:00 00:00:00"],
                         ids=["blank", "zero"])
def test_a_blank_time_is_no_witness(tmp_path, taken):
    f = Folder(tmp_path, taken=A)
    write_tiff(f.tif, 2)
    com = load("jxl_photo_common")
    com._tiff_patch_page(str(f.tif), 0,
                         subdirs={"ExifIFD": {36867: (2, 20, taken.encode() + b"\0")},
                                  "GPS": {}, "Interop": {}}, src_bo="<")
    assert com._picture_moments(f.tif) == []
    set_date(f.tif, OLD)
    assert f.sync() == 0 and f.skipped()


@needs_tools
def test_a_compressed_exif_is_no_witness(tmp_path):
    imagecodecs = pytest.importorskip("imagecodecs")
    f = Folder(tmp_path, taken=A)
    out, b, i = b"", f.jxl.read_bytes(), 0
    while i < len(b):
        size = struct.unpack(">I", b[i:i + 4])[0] or len(b) - i
        whole = b[i:i + size]
        if whole[4:8] == b"Exif":
            p = b"Exif" + bytes(imagecodecs.brotli_encode(whole[8:]))
            whole = struct.pack(">I", len(p) + 8) + b"brob" + p
        out, i = out + whole, i + size
    f.jxl.write_bytes(out)
    said = load("jxl_photo_common")._jxl_says(f.jxl)
    assert said.moment is None and said.srcs and said.why is None
    write_tiff(f.tif, 2, taken=B)
    assert f.sync() == 0 and f.skipped()


@needs_tools
def test_a_refused_tiff_is_never_sent_nor_moved(tmp_path):
    """--on-imperfect copies what has no JXL beside the others: not a TIFF
    whose name another photo holds there."""
    src, out = tmp_path / HOSTILE / "in", tmp_path / HOSTILE / "out"
    write_tiff(src / "0001.tif", 1, taken=A)
    go = (src, out, "--mode", "2", "--sync", "--on-imperfect", "all")
    assert encode(tmp_path, *go)[0] == 0
    write_tiff(src / "0001.tif", 2, taken=B)
    rc, text = encode(tmp_path, *go)
    assert rc == 1 and REFUSED in text
    assert [p.name for p in out.iterdir() if p.suffix != ".txt"] == ["0001.jxl"], text[-2000:]
    assert (src / "0001.tif").exists()


@needs_tools
def test_the_record_of_a_restamp_that_goes_on_as_a_sync(tmp_path):
    """The dry run too reads the record the real run will have written."""
    f = Folder(tmp_path, taken=A)
    f.rename()
    rc, dry = run(tmp_path, "jxl_tiff_encoder", f.dir, "--mode", "8", "--restamp-then-sync",
                  "--dry-run", *FAST)
    assert rc == 0 and ELSEWHERE not in dry, dry[-3000:]
    assert f.sync(base=("--mode", "8", "--restamp-then-sync")) == 0, f.out[-3000:]
    assert ELSEWHERE not in f.out and f.skipped()
    assert load("jxl_photo_common")._source_path_id(f.tif) in " ".join(relation(f.jxl))


def test_the_moment_rule():
    com = load("jxl_photo_common")
    a, b = (A, None), (B, None)
    assert com._other_moment([a], b) and not com._other_moment([a], a)
    assert not com._other_moment([], b) and not com._other_moment([a], None)
    assert not com._other_moment([a, b], b)
    assert not com._other_moment([(A, "14")], (A, "140"))
    assert not com._other_moment([(A, "14")], (A, None))
    assert com._other_moment([(A, "14")], (A, "15"))
    assert com._other_moment([(A, "05")], (A, "5"))


def test_the_same_scene():
    """The two sides of the limit, on made pictures of every shape."""
    com = load("jxl_photo_common")

    def like(a, b):
        return com._scene_correlation(com._scene_copy(a), com._scene_copy(b))
    p = [np.round(scene(n) * 65535).astype(np.uint16) for n in (1, 2)]
    grey = p[0].mean(-1).astype(np.uint16)
    alpha = np.dstack([p[0], np.full(p[0].shape[:2], 65535, np.uint16)])
    for same in (p[0], grey, alpha, (p[0] >> 8).astype(np.uint8), p[0][::2, ::2],
                 np.round((scene(1) ** 2) * 65535).astype(np.uint16)):
        assert like(p[0], same) > com._SAME_SCENE_MIN + 0.1
    assert like(*p) < 0.2
    assert like(p[0], p[0][40:, 30:]) is None
    assert like(p[0], p[0][20:, 30:]) < 0.3
    assert like(p[0], np.rot90(p[0])) is None
    assert like(p[0], np.zeros_like(p[0])) < 0.3
    assert like(np.zeros((1, 4000, 3), np.uint16), p[0]) is None
    # What holds nothing to tell it by gives no certain answer.
    flat, grain = np.full_like(p[0], 20000), np.round(_grain(1) * 65535).astype(np.uint16)
    why = com._other_scene_why
    assert why(lambda: p[0], lambda: p[0]) == (None, True)
    assert why(lambda: p[0], lambda: p[1]) == ("their pictures show another scene", True)
    assert why(lambda: p[0], lambda: flat)[1] and why(lambda: grain, lambda: p[0])[1]
    for a, b in ((flat, flat), (grain, flat), (grain, np.round(_grain(2) * 65535))):
        assert why(lambda: a, lambda: b) == ("their pictures hold too little to compare", False)
    assert why(lambda: p[0], lambda: 1 / 0)[1] is False


def test_the_boxes_of_a_jxl_in_one_open(tmp_path):
    """_jxl_plain_xmp answers as before round 130, whatever sits behind the
    XMP; the EXIF is found on either side of it."""
    com = load("jxl_photo_common")
    head = b"\x00\x00\x00\x0cJXL \r\n\x87\n"

    def box(typ, data, size=None):
        return struct.pack(">I", len(data) + 8 if size is None else size) + typ + data
    f = tmp_path / "旅 [1].jxl"
    x, e = box(b"xml ", b"<x/>"), box(b"Exif", b"\0\0\0\0II*\0")
    cases = {
        head + x + e: (e[8:], b"<x/>", None), head + e + x: (e[8:], b"<x/>", None),
        head + x: (None, b"<x/>", None), head + e: (e[8:], b"", None), head: (None, b"", None),
        head + box(b"brob", b"Exif123") + x: (None, b"<x/>", None),
        head + box(b"brob", b"xml 123") + e: (e[8:], None, None),
        head + x + box(b"jxlc", b"abc", 900): (None, b"<x/>", None),
        head + e + box(b"xml ", b"<y/>", 0): (e[8:], b"<y/>", None),
        b"\xff\x0a123456789012": (None, b"", None)}
    for data, want in cases.items():
        f.write_bytes(data)
        assert com._jxl_plain_boxes(f) == want, data
        assert com._jxl_plain_xmp(f) == want[1]
    for data, why in ((b"", "empty"), (b"RIFF" * 9, "not a JXL"),
                      (head + box(b"jxlc", b"abc", 900) + x, "past its end"),
                      (head + box(b"jxlc", b"", 3), "damaged"), (head + b"\0\0", "cut short")):
        f.write_bytes(data)
        assert com._jxl_plain_boxes(f)[1] is None and why in com._jxl_plain_boxes(f)[2]
        with pytest.raises(com._MarksUnreadable, match=why):
            com._jxl_plain_xmp(f)
    assert com._jxl_says(tmp_path / "none.jxl").moment is None
