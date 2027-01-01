"""3.0.0-beta2: likeness may stop a run, never let it write over what can be the only
copy of a photo (the film edge: scans in one holder are alike whatever they show).

An output that is there is written over by a file that is PROVEN to be its photo: the
same bytes, the same picture, or one made from the other. The one sure sign beside
that is the same capture time, written by a camera; where a camera wrote both times and
they differ, a likeness of the whole picture and of its middle is enough (a corrected
clock). The rows are those of the plan of 26 December 2026, section 2: rows 18 and 19
(a plain sync after an earlier delete) are not mended here."""
import re
import shutil
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("tifffile")
import tifffile  # noqa: E402

from _r130_helpers import (A, B, DELETE, FAST, HOSTILE, OLD, dry_then_real, load,  # noqa: E402
                           needs_tools, pixels, refused_photos, run, scene, set_date, tag,
                           write_jpeg, write_png, write_tiff)
from gui import routine  # noqa: E402

ENC, DEC, TRA, REC = ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_jpeg_transcoder",
                      "jxl_recompressor")
REPLACE = ("--undated-other-scene", "replace")
ROLL = "2024:01:01 00:00:05"                    # frame 6 of any roll of that day
OTHER_DAY = "2024:06:01 00:00:05"
CONVERT = ("--force-convert", "--effort", "1", "--workers", "2")
com = load("jxl_photo_common")


def edged(a, light=.98):
    """A frame in its holder: that alone makes any two of them one scene. The last
    grain is its own in each scan."""
    x = np.full((280, 360, 3), light)
    x[12:-12, 12:-12] = .08
    x[26:-26, 26:-26] = .9
    x[36:-36, 36:-36] = a
    return np.clip(x + np.random.default_rng(int(a[0, 0, 0] * 1e9)).normal(0, .003, x.shape), 0, 1)


ONE, TWO = (edged(scene(n, 208, 288)) for n in (1, 2))
EDITED, BLANK = ONE ** 1.2, np.clip(.5 + np.random.default_rng(1).normal(0, .003, ONE.shape), 0, 1)
FOG = np.clip(.45 + np.random.default_rng(2).normal(0, .003, ONE.shape), 0, 1)
GO, NO = "goes", "named"


def shot(when):
    return {"taken": when}


def roll(when):
    return {"taken": when, "shot": False}


# row: (what was archived, its time), (what comes, its time), its date,
#      a plain sync, a run that deletes, is it `--undated-other-scene`'s?
ROWS = {
    "01 new export": ((ONE, shot(A)), (EDITED, shot(A)), 60, GO, GO, False),
    "01 cropped": ((ONE, shot(A)), (ONE[40:, 30:], shot(A)), 60, GO, GO, False),
    "02 clock": ((ONE, shot(A)), (EDITED, shot(B)), 60, GO, GO, False),
    "02 clock, fog": ((BLANK, shot(A)), (BLANK, shot(B)), 60, GO, GO, False),
    "03 one frame": ((ONE, shot(A)), (TWO, shot(B)), 60, NO, NO, False),
    "03 fog": ((BLANK, shot(A)), (FOG, shot(B)), 60, NO, NO, False),
    "04 one second": ((ONE, shot(A)), (TWO, shot(A)), 60, GO, GO, False),
    "05 older": ((ONE, shot(A)), (TWO, shot(B)), OLD - 9, NO, NO, False),
    "06 two rolls": ((ONE, roll(ROLL)), (TWO, roll(OTHER_DAY)), 60, NO, NO, False),
    "06 one of a camera": ((ONE, shot(A)), (TWO, roll(OTHER_DAY)), 60, NO, NO, False),
    "07 date corrected": ((ONE, roll(ROLL)), (ONE, roll(OTHER_DAY)), 60, GO, GO, False),
    "08 and edited": ((ONE, roll(ROLL)), (EDITED, roll(OTHER_DAY)), 60, NO, NO, False),
    "09 one day": ((ONE, roll(ROLL)), (TWO, roll(ROLL)), 60, GO, NO, True),
    "10 edited": ((ONE, roll(ROLL)), (EDITED, roll(ROLL)), 60, GO, NO, True),
    "11 no time": ((ONE, {}), (TWO, {}), 60, GO, NO, True),
    "12 a title added": ((ONE, {}), (ONE, {"title": "x"}), 60, GO, GO, False),
    "12 a date added": ((ONE, {}), (ONE, roll(ROLL)), 60, GO, GO, False),
    "15 worked on": ((ONE, {}), (EDITED, {}), 60, GO, NO, True),
    "15 dated and worked on": ((ONE, {}), (EDITED, roll(ROLL)), 60, GO, NO, True),
    "16 blank": ((BLANK, {}), (FOG, {}), 60, GO, NO, True),
    "20 older": ((ONE, {}), (TWO, {}), OLD - 9, "stays", "stays", False),
}


def folder(tmp, which, write=write_tiff, ending="tif", rows=ROWS, name="a"):
    """The files of one side of the table."""
    d = tmp / HOSTILE / name
    for row, spec in rows.items():
        picture, how = spec[which]
        date, f = spec[2] if which else OLD, d / f"{row}.{ending}"
        write(f, picture, date=date, **{k: v for k, v in how.items() if k != "title"})
        if "title" in how:
            tag(f, f"-XMP-dc:Title={how['title']}")
            set_date(f, date)
    return d


def look(files):
    return {f.stem: (f.read_bytes(), f.stat().st_mtime_ns) for f in files}


def judge(rows, before, after, out, want):
    """What became of each row's output; a refused one keeps its bytes and its date."""
    named = {Path(f).stem for f in refused_photos(out)}
    got = {}
    for row in rows:
        assert row not in named or before[row] == after[row], row
        got[row] = NO if row in named else "stays" if before[row] == after[row] else GO
    assert got == {r: s[want] for r, s in rows.items()}, out[-6000:]


def reasons(out):
    from _r128_helpers import summary
    return {Path(e["file"]).stem: e["reason"] for e in summary(out)["not_perfect"]}


def table(tmp, script, go, put, outputs, rows=ROWS, back=False):
    """The runs of a script over the table: a plain sync, one that deletes, and with
    "replace". `put(which)` lays one side of the table there, `outputs()` what it made."""
    put(0)
    rc, out = run(tmp, script, *go)
    assert rc == 0, out[-3000:]
    first = {f: (f.read_bytes(), f.stat().st_mtime) for f in outputs()}

    def again():
        for f, (data, when) in first.items():
            f.write_bytes(data)
            set_date(f, when)
        put(1)
        return look(outputs())
    for more, want in (((), 3), (DELETE, 4)):
        before = again()
        rc, out = dry_then_real(tmp, script, *go, "--sync", *more)
        assert rc == 1, out[-3000:]
        judge(rows, before, look(outputs()), out, want)
        if not more:
            # The window says "can be the only copy" of what its Sync did not write over.
            for row, why in reasons(out).items():
                if row[:2] in ("06", "08"):
                    assert routine._ONLY_COPY.search(why), why
    before = again()
    rc, out = run(tmp, script, *go, "--sync", *DELETE, *REPLACE, "--summary-json")
    judge({r: (*s[:4], GO if s[5] else s[4], s[5]) for r, s in rows.items()}, before,
          look(outputs()), out, 4)
    over = {Path(x).stem for x in re.findall(r"written over: (.+)", out)}
    assert over == {r for r, s in rows.items() if s[5]}, out[-4000:]


# ------------------------------------------------ the rows, script by script

@needs_tools
@pytest.mark.parametrize("distance", ["0", "0.05"])
def test_the_encoder(tmp_path, distance):
    d = tmp_path / HOSTILE / "a"
    table(tmp_path, ENC, (d, "--mode", "8", "--distance", distance, "--scan-distance", "same", *FAST),
          lambda which: folder(tmp_path, which), lambda: sorted(d.glob("*.jxl")))


@needs_tools
@pytest.mark.parametrize("ending", ["png", "jpg"])
def test_the_transcoder(tmp_path, ending):
    d = tmp_path / HOSTILE / "a"
    # (Little is left of the grain of these made-up frames at quality 92, and the grain
    # proves a picture against a lossy JXL. Real scans of a lab pass at 92.)
    write = {"png": write_png, "jpg": lambda *a, **k: write_jpeg(
        *a, **k, quality=100, subsampling=0)}[ending]
    table(tmp_path, TRA, (d, "--mode", "8", "--distance", "0.05", *CONVERT),
          lambda which: folder(tmp_path, which, write, ending), lambda: sorted(d.glob("*.jxl")))


def masters(tmp, rows):
    """The JXLs of both sides, each made from TIFFs of one path."""
    made = {}
    for which in (0, 1):
        t = folder(tmp, which, rows=rows, name="t")
        made[which] = tmp / HOSTILE / f"made{which}"
        rc, out = run(tmp, ENC, t, made[which], "--mode", "2", "--distance", "0.05", *FAST)
        assert rc == 0, out[-3000:]
    return made


def put_masters(made, d, rows):
    def put(which):
        d.mkdir(exist_ok=True)
        for f in made[which].glob("*.jxl"):
            shutil.copyfile(f, d / f.name)
            set_date(d / f.name, rows[f.stem][2] if which else OLD)
    return put


@needs_tools
def test_the_decoder(tmp_path):
    """The TIFF that is there came from the first JXL; another JXL lies there now."""
    d, made = tmp_path / HOSTILE / "m", masters(tmp_path, ROWS)
    table(tmp_path, DEC, (d, "--mode", "8", "--no-preview", "--workers", "2"),
          put_masters(made, d, ROWS), lambda: sorted(d.glob("*.tif")))


@needs_tools
def test_the_recompressor(tmp_path):
    d, small, made = tmp_path / HOSTILE / "m", tmp_path / HOSTILE / "small", masters(tmp_path, ROWS)
    table(tmp_path, REC, (d, small, "--mode", "2", "--distance", "0.2", "--effort", "1",
                          "--no-preflight", "--workers", "2"),
          put_masters(made, d, ROWS), lambda: sorted(small.glob("*.jxl")))


@needs_tools
def test_a_png_that_takes_the_jxl_s_place(tmp_path):
    """JXL to 16-bit PNG: a copy that follows its master, but where the run deletes the
    JXL it is asked like the others."""
    d, made = tmp_path / HOSTILE / "m", masters(tmp_path, ROWS)
    go = (d, "--mode", "8", "--from-jxl", "--format", "png", "--bit-depth", "16", "--effort", "1",
          "--workers", "2")
    rows = {r: (*s[:3], "stays" if r[:2] == "20" else NO if r[:2] == "05" else GO, *s[4:])
            for r, s in ROWS.items()}
    table(tmp_path, TRA, go, put_masters(made, d, ROWS), lambda: sorted(d.glob("*.png")), rows)


# ------------------------------------------------ a TIFF that came back from its JXL

def rework(path, change, drop=False, more=None):
    """Saved again by another program, which keeps the XMP or drops it."""
    with tifffile.TiffFile(str(path)) as t:
        pages, tags = [p.asarray() for p in t.pages if not p.is_reduced], t.pages[0].tags
        xmp = bytes(tags[700].value) if 700 in tags else None
    keep = [] if drop or not xmp else [(700, 1, len(xmp), xmp, True)]
    top = np.iinfo(pages[0].dtype).max
    with tifffile.TiffWriter(str(path)) as w:
        for i, a in enumerate(pages + ([more] if more is not None else [])):
            a = (np.clip(change(a / top), 0, 1) * top).round().astype(a.dtype) if i < len(pages) else a
            w.write(a, photometric="rgb", metadata=None, extratags=keep if not i else [])
    set_date(path, 60)


def pages_of(path, bits, *pictures):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tifffile.TiffWriter(str(path)) as w:
        for a in pictures:
            w.write(pixels(a, bits), photometric="rgb", metadata=None)
    set_date(path, OLD)


@needs_tools
@pytest.mark.parametrize("bits, distance", [(8, "0"), (16, "0"), (16, "0.1")])
def test_a_tiff_that_came_back_and_was_worked_on(tmp_path, bits, distance):
    """Its photo is the JXL's, whatever was done to it since: rows 13, 14, 23, 26. That it is
    a decode of ours is not enough: of this very JXL."""
    d, b = tmp_path / HOSTILE / "a", tmp_path / HOSTILE / "b"
    one = ("brighter", "cropped", "clock", "rated", "rated and unread", "preview", "dropped",
           "of another")
    go = ("--mode", "8", "--distance", distance, "--scan-distance", "same", *FAST)
    for photo in (TWO, ONE):            # two rolls, one after the other at one path
        if d.exists():
            d.rename(b)
        for name in one:
            write_tiff(d / f"{name}.tif", photo, bits=bits, taken=A if name == "clock" else None)
        pages_of(d / "two pages.tif", bits, ONE, TWO)
        rc, out = run(tmp_path, ENC, d, *go, *DELETE)
        assert rc == 0 and not list(d.glob("*.tif")), out[-3000:]
        rc, out = run(tmp_path, DEC, d, "--mode", "8", "--workers", "2")
        assert rc == 0, out[-3000:]
    cut = lambda a: a[40:, 30:]
    for name in ("rated", "rated and unread"):
        tag(d / f"{name}.jxl", "-XMP-xmp:Rating=5")
    rework(d / "brighter.tif", lambda a: a ** .8)
    rework(d / "two pages.tif", lambda a: a ** .8)
    rework(d / "cropped.tif", cut)
    rework(d / "rated.tif", cut)
    rework(d / "clock.tif", cut)                # a camera's photo, its clock corrected since
    tag(d / "clock.tif", f"-ExifIFD:DateTimeOriginal={B}", "-ExifIFD:ExposureTime=1/125")
    set_date(d / "clock.tif", 60)
    rework(d / "preview.tif", cut, more=pixels(ONE[::4, ::4], bits))
    rework(d / "dropped.tif", cut, drop=True)
    shutil.copyfile(b / "of another.tif", d / "of another.tif")
    rework(d / "of another.tif", lambda a: a ** .8)
    # Another JXL of ours lies there now, and it was rated: neither its bytes nor its pixels.
    shutil.copyfile(b / "rated and unread.jxl", d / "rated and unread.jxl")
    rework(d / "rated and unread.tif", cut)
    before = look(d.glob("*.jxl"))
    rc, out = dry_then_real(tmp_path, ENC, d, *go, "--sync", *DELETE)
    names = ["dropped", "of another", "rated and unread"]
    assert rc == 1 and refused_photos(out) == [str(d / f"{n}.tif") for n in names], out[-5000:]
    after = look(d.glob("*.jxl"))
    assert {n for n in before if before[n] == after[n]} == set(names)
    assert sorted(f.stem for f in d.glob("*.tif")) == names


@needs_tools
def test_the_way_back_over_a_tiff(tmp_path):
    """The decoder, --overwrite, two dates of a roll: the TIFF it came from, a decode of
    this JXL worked on since, and one that holds a picture more than the JXL."""
    d = tmp_path / HOSTILE / "a"
    for name in ("the source", "its decode", "a page more", "edited"):
        write_tiff(d / f"{name}.tif", ONE, **roll(ROLL))
    assert run(tmp_path, ENC, d, "--mode", "8", "--distance", "0.05", *FAST)[0] == 0
    (d / "its decode.tif").unlink()
    assert run(tmp_path, DEC, d / "its decode.jxl", "--mode", "0")[0] == 0
    rework(d / "its decode.tif", lambda a: a[40:, 30:])
    pages_of(d / "a page more.tif", 16, ONE, TWO)
    write_tiff(d / "edited.tif", EDITED, **roll(ROLL))
    for name in ("its decode", "a page more", "edited"):
        tag(d / f"{name}.tif", f"-ExifIFD:DateTimeOriginal={OTHER_DAY}")
    tag(d / "the source.jxl", f"-ExifIFD:DateTimeOriginal={OTHER_DAY}")
    before = {f.name: f.read_bytes() for f in d.glob("*.tif")}
    rc, out = dry_then_real(tmp_path, DEC, d, "--mode", "8", "--overwrite", "--no-preview")
    names = ["a page more", "edited"]
    assert rc == 1 and refused_photos(out) == [str(d / f"{n}.jxl") for n in names], out[-4000:]
    assert "has other pages than the JXL(s)" in reasons(out)["a page more"]
    assert "nor decoded from it, nor the same picture" in reasons(out)["edited"]
    assert {n for n in before if before[n] == (d / n).read_bytes()} == {f"{n}.tif" for n in names}


# ------------------------------------------------ what only looks unproven, and what only looks proven

@needs_tools
def test_a_rolls_date_corrected_at_any_distance(tmp_path):
    """Nobody touched the picture, but at these distances the JXL has lost its grain: the
    run would write the very picture data that is there. Encoder, then recompressor (its
    own distance); then 8-bit TIFFs of masters without loss. An edit is still named."""
    t, m, small, back = (tmp_path / HOSTILE / n for n in ("t", "m", "small", "back"))
    enc = (ENC, t, m, "--mode", "2", "--distance", "0.5", *FAST)
    rec = (REC, m, small, "--mode", "2", "--effort", "1", "--no-preflight", "--on-scan", "convert")
    for name in ("same", "edited"):
        write_tiff(t / f"{name}.tif", ONE, **roll(ROLL))
    assert run(tmp_path, *enc)[0] == run(tmp_path, *rec)[0] == 0
    write_tiff(t / "edited.tif", EDITED, **roll(ROLL))
    for f in t.glob("*.tif"):
        tag(f, f"-ExifIFD:DateTimeOriginal={OTHER_DAY}")
        set_date(f, 60)
    rc, out = dry_then_real(tmp_path, *enc, "--sync")
    assert rc == 1 and refused_photos(out) == [str(t / "edited.tif")], out[-4000:]
    (m / "edited.jxl").unlink()
    assert run(tmp_path, *enc, "--sync")[0] == 0
    for j in m.glob("*.jxl"):
        set_date(j, 120)
    rc, out = dry_then_real(tmp_path, *rec, "--sync")
    assert rc == 1 and refused_photos(out) == [str(m / "edited.jxl")], out[-4000:]

    shutil.rmtree(m)
    assert run(tmp_path, *enc, "--distance", "0")[0] == 0
    dec = (DEC, m, back, "--mode", "2", "--depth", "8", "--no-preview")
    assert run(tmp_path, *dec)[0] == 0
    for j in m.glob("*.jxl"):
        tag(j, f"-ExifIFD:DateTimeOriginal={ROLL}")
        set_date(j, 60)
    rc, out = dry_then_real(tmp_path, *dec, "--sync")
    assert rc == 0, out[-4000:]


@needs_tools
@pytest.mark.parametrize("packed", [False, True])
def test_a_line_of_checksums_speaks_of_one_jxl(tmp_path, packed):
    """checksums.md5 names a file, not a photo: the JXL it was written for was moved away,
    as the refusals advise, and the JXL of that name is another roll's only copy."""
    d, away = tmp_path / HOSTILE / "a", tmp_path / HOSTILE / "away"
    f, j, first = d / "0001.jpg", d / "0001.jxl", {"quality": 100, "subsampling": 0}
    away.mkdir(parents=True)
    write_jpeg(f, ONE, **first)
    assert run(tmp_path, TRA, d, "--mode", "8", "--force-transcode", "--effort", "1")[0] == 0
    mine = f.read_bytes()
    j.rename(away / j.name)
    write_jpeg(f, TWO, **first)
    if packed:
        write_jpeg(away / "b" / f.name, TWO, **first)
        assert run(tmp_path, TRA, away / "b", "--mode", "8", "--force-transcode", "--no-md5",
                   "--effort", "1")[0] == 0
        shutil.copyfile(away / "b" / j.name, j)
        f.unlink()
    else:
        rc, out = run(tmp_path, TRA, d, "--mode", "8", *CONVERT, *DELETE)
        assert rc == 0 and not f.exists(), out[-3000:]
    before = j.read_bytes()
    f.write_bytes(mine)
    set_date(f, 60)
    rc, out = dry_then_real(tmp_path, TRA, d, "--mode", "8", *CONVERT, "--sync", *DELETE)
    assert rc == 1 and refused_photos(out) == [str(f)] and j.read_bytes() == before, out[-4000:]


@needs_tools
def test_marks_copied_into_another_scan(tmp_path):
    """`exiftool -tagsfromfile x -all:all` carries the marks of a decode, or of an export,
    into any scan: another photo in the same holder is still another photo."""
    d, back = tmp_path / HOSTILE / "a", tmp_path / "back"
    for name in ("decode", "export"):
        write_tiff(d / f"{name}.tif", ONE)
    go = (ENC, d, "--mode", "8", "--distance", "0.05", *FAST)
    assert run(tmp_path, *go, *DELETE)[0] == 0
    assert run(tmp_path, DEC, d, back, "--mode", "2")[0] == 0
    assert run(tmp_path, TRA, d, back, "--mode", "2", "--from-jxl", "--format", "jpeg")[0] == 0
    for f in (back / "decode.tif", next(back.glob("export.jp*g"))):
        write_tiff(d / f"{f.stem}.tif", TWO)
        tag(d / f"{f.stem}.tif", "-tagsfromfile", str(f), "-all:all")
        assert b"jxlphoto-srcsum:" in (d / f"{f.stem}.tif").read_bytes()
        set_date(d / f"{f.stem}.tif", 60)
    before = look(d.glob("*.jxl"))
    rc, out = dry_then_real(tmp_path, *go, "--sync", *DELETE)
    assert rc == 1 and len(refused_photos(out)) == 2, out[-4000:]
    assert look(d.glob("*.jxl")) == before


# ------------------------------------------------ the middle

def test_a_frame_makes_two_photos_alike_their_middles_do_not():
    why = com._other_scene_why
    one, two, edited = (lambda a=a: pixels(a) for a in (ONE, TWO, EDITED))
    assert why(one, two) == (None, True)                        # what beta 1 went by
    assert why(one, two, middle=True) == ("their pictures show another scene", True)
    assert why(one, edited, middle=True) == (None, True)
    # At another size the two small copies are not of the same number of points.
    for k in (2, 3):
        assert why(one, lambda: pixels(ONE[::k, ::k]), middle=True) == (None, True)
    assert why(one, lambda: pixels(ONE[:9]), middle=True)[0]
    strip = pixels(np.repeat(ONE[100:102], 1, 0))
    assert why(lambda: strip, lambda: strip, middle=True)[1] is not None


def test_a_decode_is_known_by_no_path(tmp_path):
    """jxlphoto-src names a place: another roll's JXL can lie there now."""
    enc, f = load(ENC), tmp_path / "x.tif"
    jxl = tmp_path / "x.jxl"
    jxl.write_bytes(b"not one")
    packet = f"<x>jxlphoto-src:{com._source_path_id(jxl)} {{}}</x>".format
    for marks, want in (("", False), ("jxlphoto-srcsum:" + "0" * 16, False),
                        ("jxlphoto-srcsum:" + enc._file_content_id(jxl), True),
                        (f"jxlphoto-reduced:none:{'0' * 16}:{enc._file_content_id(jxl)}", True)):
        xmp = packet(marks).encode()
        tifffile.imwrite(str(f), pixels(ONE), photometric="rgb",
                         extratags=[(700, 1, len(xmp), xmp, True)])
        assert com._decoded_from(enc._G, f, [jxl]) is want, marks
    assert com._decoded_from(enc._G, f, []) is False
    # What cannot be read is no yes, and stops nobody from asking the picture.
    assert com._decoded_from(enc._G, f, [tmp_path / "gone.jxl"]) is False
    f.write_bytes(b"II*\0" + b"\xff" * 9)
    assert com._decoded_from(enc._G, f, [jxl]) is False
