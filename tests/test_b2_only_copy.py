"""3.0.0-beta2: a JXL that a run made and whose original that run then deletes remembers
it (jxlphoto-only:1), and no later run writes over it without a proof, a plain sync
neither (the plan of 26 December 2026, rows 18 and 19).

The hole: scans without a camera's time, archived and deleted; new scans under those
names; a plain sync: 12 of 12 JXLs written over, exit 0. Older JXLs have no mark: the
run says at its end how many it made again that way."""
import shutil

import numpy as np
import pytest

pytest.importorskip("tifffile")
import tifffile  # noqa: E402

import test_b2_proof_for_overwrite as b2  # noqa: E402
from _r130_helpers import (A, B, DELETE, FAST, HOSTILE, OLD, dry_then_real, load,  # noqa: E402
                           needs_tools, refused_photos, relation, run, set_date, summary,
                           tag, write_jpeg, write_png, write_tiff)
from gui import routine  # noqa: E402

ENC, DEC, TRA, REC = b2.ENC, b2.DEC, b2.TRA, b2.REC
ONE, TWO, EDITED, BLANK, FOG = b2.ONE, b2.TWO, b2.EDITED, b2.BLANK, b2.FOG
GO, NO, shot, roll = b2.GO, b2.NO, b2.shot, b2.roll
MARK = "jxlphoto-only:1"
AGAIN = "Made again from files without a camera's time"
com = load("jxl_photo_common")

# What was archived and its time, what comes and its time, its date, a plain sync where
# the original stayed (as before), and where the run deleted it.
ROWS = {
    "01 new export": ((ONE, shot(A)), (EDITED, shot(A)), 60, GO, GO),
    "02 clock": ((ONE, shot(A)), (EDITED, shot(B)), 60, GO, GO),
    "03 one frame": ((ONE, shot(A)), (TWO, shot(B)), 60, NO, NO),
    "04 one second": ((ONE, shot(A)), (TWO, shot(A)), 60, GO, GO),
    "09 one day": ((ONE, roll(b2.ROLL)), (TWO, roll(b2.ROLL)), 60, GO, NO),
    "10 edited": ((ONE, roll(b2.ROLL)), (EDITED, roll(b2.ROLL)), 60, GO, NO),
    "11 no time": ((ONE, {}), (TWO, {}), 60, GO, NO),
    "12 a title": ((ONE, {}), (ONE, {"title": "x"}), 60, GO, GO),
    "12 a date": ((ONE, {}), (ONE, roll(b2.ROLL)), 60, GO, GO),
    "16 blank": ((BLANK, {}), (FOG, {}), 60, GO, NO),
    "20 older": ((ONE, {}), (TWO, {}), OLD - 9, "stays", "stays"),
}
# No camera wrote their time, and nobody asked whether they are the photo that is there.
UNASKED = {"09 one day", "10 edited", "11 no time", "12 a title", "12 a date", "16 blank"}


def marked(jxl):
    return relation(jxl).count(MARK)


def table(tmp, script, go, put, outputs, archive):
    """Archived by a run that keeps the originals, then by one that deletes them; the other
    files come, and a plain sync over them, and once more with `replace`."""
    for more, want in (((), 3), (DELETE, 4)):
        for f in outputs():
            f.unlink()
        put(0)
        rc, out = archive(more)
        assert rc == 0, out[-3000:]
        assert {marked(f) for f in outputs()} == {bool(more)}
        put(1)
        before = b2.look(outputs())
        rc, out = dry_then_real(tmp, script, *go, "--sync")
        assert rc == 1, out[-3000:]                 # (03, as in every run)
        b2.judge(ROWS, before, b2.look(outputs()), out, want)
        n = len([r for r in UNASKED if ROWS[r][want] == GO]) if not more else 0
        assert summary(out)["extras"].get(AGAIN, 0) == n, out[-3000:]
        assert (f"{AGAIN}: {n} JXL(s)" in out) == bool(n), out[-3000:]
        if more:
            for row, why in b2.reasons(out).items() - {("03 one frame", b2.reasons(out)["03 one frame"])}:
                assert routine._ONLY_COPY.search(why), (row, why)
            # What was written over has its original again: no mark, and the next edit goes.
            left = {f.stem for f in outputs() if marked(f)}
            assert left == {r for r, s in ROWS.items() if s[4] != GO}
            rc, out = run(tmp, script, *go, "--sync", "--undated-other-scene", "replace")
            assert rc == 1, out[-3000:]             # (two times by a camera: never)
            assert {f.stem for f in outputs() if marked(f)} == {"03 one frame", "20 older"}


@needs_tools
@pytest.mark.parametrize("distance", ["0", "0.05"])
def test_the_encoder(tmp_path, distance):
    d = tmp_path / HOSTILE / "a"
    go = (d, "--mode", "8", "--distance", distance, "--scan-distance", "same", *FAST)
    table(tmp_path, ENC, go, lambda w: b2.folder(tmp_path, w, rows=ROWS),
          lambda: sorted(d.glob("*.jxl")), lambda more: run(tmp_path, ENC, *go, *more))


@needs_tools
@pytest.mark.parametrize("ending", ["png", "jpg"])
def test_the_transcoder(tmp_path, ending):
    d = tmp_path / HOSTILE / "a"
    write = {"png": write_png, "jpg": lambda *a, **k: write_jpeg(
        *a, **k, quality=100, subsampling=0)}[ending]
    go = (d, "--mode", "8", "--distance", "0.05", *b2.CONVERT)
    table(tmp_path, TRA, go, lambda w: b2.folder(tmp_path, w, write, ending, ROWS),
          lambda: sorted(d.glob("*.jxl")), lambda more: run(tmp_path, TRA, *go, *more))


@needs_tools
def test_the_recompressor(tmp_path):
    """Masters recompressed into another folder and deleted; other masters come."""
    d, small, made = (tmp_path / HOSTILE / "m", tmp_path / HOSTILE / "small",
                      b2.masters(tmp_path, ROWS))
    go = (d, small, "--mode", "2", "--distance", "0.2", "--effort", "1", "--no-preflight",
          "--workers", "2", "--on-scan", "convert")
    table(tmp_path, REC, go, b2.put_masters(made, d, ROWS), lambda: sorted(small.glob("*.jxl")),
          lambda more: run(tmp_path, REC, *go, *more))


# ------------------------------------------------ where the mark goes, and where not

@needs_tools
def test_the_mark_goes_with_the_photo_and_into_no_copy(tmp_path):
    d, small, srgb, back, kept = (tmp_path / HOSTILE / n for n in
                                  ("a", "small", "srgb", "back", "kept"))
    write_tiff(d / "x.tif", ONE)
    write_tiff(kept / "y.tif", ONE)
    enc = ("--mode", "8", "--distance", "0.05", *FAST)
    assert run(tmp_path, ENC, d, *enc, *DELETE)[0] == 0
    jxl = d / "x.jxl"
    marks = relation(jxl)
    assert marks.count(MARK) == 1 and marks.index(MARK) > next(
        i for i, m in enumerate(marks) if m.startswith("jxlphoto-srcsum:"))
    # A gate keeps this one for certain (MASTER_MAX_DISTANCE): no mark.
    rc, out = run(tmp_path, ENC, kept, "--mode", "8", "--distance", "1", *FAST, *DELETE)
    assert (kept / "y.tif").exists() and not marked(kept / "y.jxl"), out[-3000:]

    rec = ("--mode", "2", "--effort", "1", "--no-preflight", "--on-scan", "convert")
    assert run(tmp_path, REC, d, small, *rec, "--distance", "0.2")[0] == 0
    assert marked(small / "x.jxl") == 1             # its original is still gone
    assert run(tmp_path, REC, d, srgb, *rec, "--distance", "0.5", "--resize-long", "200")[0] == 0
    copy = next(srgb.rglob("*.jxl"))
    assert not marked(copy)
    # A copy of a copy that replaces it is no photo's only one either.
    _rc, out = run(tmp_path, REC, srgb, tmp_path / "again", *rec, "--distance", "1", "--effort", "1",
                  "--on-regeneration", "convert", *DELETE)
    assert not any(marked(f) for f in (tmp_path / "again").rglob("*.jxl")), out[-2000:]
    # In place: the mark stays, once.
    shutil.copyfile(jxl, tmp_path / "in place.jxl")
    rc, out = run(tmp_path, REC, tmp_path / "in place.jxl", "--mode", "8", "--distance", "0.2",
                  "--effort", "1", "--no-preflight", "--on-scan", "convert", "--delete-confirm-off")
    assert rc == 0 and marked(tmp_path / "in place.jxl") == 1, out[-3000:]

    assert run(tmp_path, TRA, d, back, "--mode", "2", "--from-jxl", "--format", "png")[0] == 0
    assert run(tmp_path, TRA, d, back, "--mode", "2", "--from-jxl", "--format", "jpeg")[0] == 0
    assert run(tmp_path, TRA, d, back / "s", "--mode", "2", "--from-jxl", "--format", "jpeg",
               "--resize-long", "200")[0] == 0
    assert run(tmp_path, DEC, d, back, "--mode", "2")[0] == 0
    made = [f for f in back.rglob("*.*") if f.is_file() and f.suffix != ".txt"]
    assert len(made) == 4, made
    for f in made:
        assert MARK.encode() not in f.read_bytes(), f
    # What is made of the decode by a run that keeps it: no only copy.
    assert run(tmp_path, ENC, back / "x.tif", "--mode", "0", *enc[2:])[0] == 0
    assert not marked(back / "x.jxl")


@needs_tools
def test_a_decode_worked_on_goes_and_takes_the_mark_off(tmp_path):
    """The way of who deletes: back from the JXL, brighter, sync. The original is there
    again, so the next edit is everyday, and two pages are one photo."""
    d = tmp_path / HOSTILE / "a"
    write_tiff(d / "one.tif", ONE)
    b2.pages_of(d / "two pages.tif", 16, ONE, TWO)
    go = (ENC, d, "--mode", "8", "--distance", "0", *FAST)
    assert run(tmp_path, *go, *DELETE)[0] == 0
    assert [marked(j) for j in sorted(d.glob("*.jxl"))] == [1, 1, 1]
    assert run(tmp_path, DEC, d, "--mode", "8")[0] == 0
    for f in d.glob("*.tif"):
        b2.rework(f, lambda a: a ** .8)
    rc, out = dry_then_real(tmp_path, *go, "--sync")
    assert rc == 0 and [marked(j) for j in sorted(d.glob("*.jxl"))] == [0, 0, 0], out[-3000:]
    assert not summary(out)["extras"].get(AGAIN)    # proven: a decode of that very JXL
    write_tiff(d / "one.tif", TWO, date=120)
    rc, out = dry_then_real(tmp_path, *go, "--sync")
    assert rc == 0 and summary(out)["extras"][AGAIN] == 1, out[-3000:]


@needs_tools
@pytest.mark.parametrize("more", [("--overwrite",), ("--overwrite", "--no-overwrite-guard")])
def test_every_way_to_write_over_it(tmp_path, more):
    """--overwrite, and a folder that got another name with the guard switched off."""
    d = tmp_path / HOSTILE / "a"
    for name in ("same", "other"):
        write_tiff(d / f"{name}.tif", ONE)
    go = ("--mode", "8", "--distance", "0.05", *FAST)
    assert run(tmp_path, ENC, d, *go, *DELETE)[0] == 0
    if len(more) > 1:
        d = d.rename(d.with_name("b"))
    write_tiff(d / "same.tif", ONE, date=60)
    write_tiff(d / "other.tif", TWO)
    was = (d / "other.jxl").read_bytes()
    rc, out = dry_then_real(tmp_path, ENC, d, *go, *more)
    assert rc == 1 and refused_photos(out) == [str(d / "other.tif")], out[-4000:]
    assert (d / "other.jxl").read_bytes() == was and not marked(d / "same.jxl")
    assert not summary(out)["extras"].get(AGAIN)    # the same bytes are a proof


@needs_tools
def test_a_mark_in_a_compressed_box_is_found(tmp_path):
    """--compress-metadata: Python cannot read such a box, ExifTool does; and a camera's
    photo whose JXL has its EXIF compressed (any from before v2.19.2) is no roll's."""
    d = tmp_path / HOSTILE / "a"
    ways = {"scan": (ONE, TWO, {}), "camera": (ONE, EDITED, {"taken": A})}
    for name, (a, _b, how) in ways.items():
        write_jpeg(d / f"{name}.jpg", a, quality=100, **how)
    go = (TRA, d, "--mode", "8", "--distance", "0.05", *b2.CONVERT)
    assert run(tmp_path, *go, "--compress-metadata", *DELETE)[0] == 0
    assert not list(d.glob("*.jpg"))
    for j in d.glob("*.jxl"):
        assert com._jxl_says(j).packed == ("Exif", "xml ") if j.stem == "camera" else ("xml ",)
        assert MARK.encode() not in j.read_bytes()
    for name, (_a, b, how) in ways.items():
        write_jpeg(d / f"{name}.jpg", b, quality=100, date=60, **how)
    for more in ((), DELETE):
        rc, out = dry_then_real(tmp_path, *go, "--sync", *more, *(("--dry-run",) if not more else ()))
        assert refused_photos(out) == [str(d / "scan.jpg")], out[-4000:]
    assert not (d / "camera.jpg").exists() and (d / "scan.jpg").exists()


def test_no_read_more_where_nothing_is_to_do(tmp_path, monkeypatch):
    """The mark lies in the box that was read already, and a compressed one is only opened
    for a JXL that is about to be written over."""
    asked = []
    monkeypatch.setattr(com, "_open_packed", lambda g, paths: asked.append(set(paths)))
    says = com._JxlSays(None, (), None, None, (), True, ())
    case = lambda skip: com._OutputCase("a", tmp_path / "a.tif", tmp_path / "a.jxl", skip, None)
    enc = load(ENC)
    f = lambda c, proof: com._find_other_photos(enc._G, [c], lambda c: [], lambda c: says,
                                                proof=proof)[0]
    assert not f(case(True), lambda c: 1 / 0)       # a skip: no proof, nothing opened
    assert "can be the only copy" in f(case(False), lambda c: "no")["a"].why
    assert not f(case(False), lambda c: None)
    assert "nothing proves" in f(case(False), lambda c: 1 / 0)["a"].why
    assert asked == []


@needs_tools
@pytest.mark.parametrize("more", [(), DELETE])
def test_a_decode_cropped_in_its_proportions_or_saved_without_its_preview_goes(tmp_path, more):
    """The way of who deletes: back from the JXL, cropped as every program does it, or saved by
    one that keeps the picture alone; a scan of SilverFast has a preview of 1,000 pixels, whose
    JXL then lies there still."""
    d = tmp_path / HOSTILE / "a"
    small = np.clip(ONE[::2, ::2], 0, 1)
    write_tiff(d / "crop.tif", ONE)
    for name in ("alone", "alone and cropped"):
        b2.pages_of(d / f"{name}.tif", 16, ONE, small)
    go = (ENC, d, "--mode", "8", "--distance", "0", *FAST)
    assert run(tmp_path, *go, *DELETE)[0] == 0
    assert len(list(d.glob("*.jxl"))) == 5 and all(relation(j).count(MARK) == 1 for j in d.glob("*.jxl"))
    assert run(tmp_path, DEC, d, "--mode", "8")[0] == 0
    h, w = ONE.shape[:2]
    crop = lambda a: a[h // 20:h - h // 20, w // 20:w - w // 20] ** .9
    b2.rework(d / "crop.tif", crop)
    for name, change in (("alone", lambda a: a ** .8), ("alone and cropped", crop)):
        with tifffile.TiffFile(d / f"{name}.tif") as t:
            a, xmp = t.pages[0].asarray(), bytes(t.pages[0].tags[700].value)
        tifffile.imwrite(d / f"{name}.tif", (change(a / 65535) * 65535).round().astype(np.uint16),
                         photometric="rgb", metadata=None, extratags=[(700, 1, len(xmp), xmp, True)])
        set_date(d / f"{name}.tif", 60)
    rc, out = dry_then_real(tmp_path, *go, "--sync", *more)
    assert rc == 0 and summary(out)["overwritten"] == 3, out[-3000:]
    assert not summary(out)["extras"].get(AGAIN)


@needs_tools
def test_the_dry_run_says_the_number_of_the_real_one(tmp_path):
    """Masters recompressed again: of the same photo, only rated since. And packed JPEGs made
    again from their own JPEGs' pixels."""
    d, small, p = (tmp_path / HOSTILE / n for n in ("m", "small", "p"))
    write_tiff(d / "x.tif", ONE)
    write_jpeg(p / "x.jpg", ONE)
    assert run(tmp_path, ENC, d, "--mode", "8", "--distance", "0", *FAST)[0] == 0
    assert run(tmp_path, TRA, p, "--mode", "8")[0] == 0
    rec = (REC, d, small, "--mode", "2", "--effort", "1", "--no-preflight", "--on-scan", "convert")
    assert run(tmp_path, *rec, "--distance", "0.5")[0] == 0
    tag(d / "x.jxl", "-XMP-xmp:Rating=4")
    set_date(d / "x.jxl", 60)
    for go in ((*rec, "--distance", "0.5", "--sync"), (*rec, "--distance", "0.7", "--overwrite"),
               (TRA, p, "--mode", "8", "--distance", "0.5", *b2.CONVERT, "--overwrite")):
        for dry in (("--dry-run",), ()):
            rc, out = run(tmp_path, *go, *dry, "--summary-json")
            assert rc == 0 and not summary(out)["extras"].get(AGAIN) and AGAIN not in out, out[-2000:]
            assert summary(out)["overwritten"] == 1
    # Another master under the name: both count it.
    shutil.rmtree(d)
    write_tiff(d / "x.tif", TWO)
    assert run(tmp_path, ENC, d, "--mode", "8", "--distance", "0", *FAST)[0] == 0
    set_date(d / "x.jxl", 120)
    for dry in (("--dry-run",), ()):
        rc, out = run(tmp_path, *rec, "--distance", "0.5", "--sync", *dry, "--summary-json")
        assert rc == 0 and summary(out)["extras"][AGAIN] == 1, out[-2000:]


# ------------------------------------------------ the rules that no test above would miss

@needs_tools
def test_no_mark_where_the_jxl_leaves_something_out(tmp_path):
    """Its original stays then, and the JXL is no only copy: a page that was left out, a video
    behind a JPEG. And one made of a delivery copy never is."""
    d, j = (tmp_path / HOSTILE / n for n in ("a", "j"))
    write_tiff(d / "plain.tif", ONE)
    b2.pages_of(d / "two.tif", 16, ONE, TWO)
    _rc, out = run(tmp_path, ENC, d, "--mode", "8", "--distance", "0", *FAST, "--multipage-mode", "ignore", *DELETE)
    assert (d / "two.tif").exists() and not (d / "plain.tif").exists(), out[-3000:]
    assert (marked(d / "two.jxl"), marked(d / "plain.jxl")) == (0, 1)
    go = ("--mode", "8", "--distance", "0.05", *b2.CONVERT, *DELETE)
    for name in ("plain", "video"):
        write_jpeg(j / f"{name}.jpg", ONE, quality=100)
    with open(j / "video.jpg", "ab") as f:
        f.write(b"\0\0\0\x18ftypmp42\0\0\0\0mp42isom" + bytes(range(256)) * 20)
    write_jpeg(j / "copy.jpg", ONE, quality=100)
    tag(j / "copy.jpg", "-XMP-dc:Relation=jxlphoto-derived:long:200")
    _rc, out = run(tmp_path, TRA, j, *go)
    assert (j / "video.jpg").exists() and not (j / "plain.jpg").exists(), out[-3000:]
    assert [marked(j / f"{n}.jxl") for n in ("plain", "video", "copy") if (j / f"{n}.jxl").exists()] == [1, 0, 0]


@needs_tools
def test_a_copy_that_carries_the_word_of_its_master_is_not_believed(tmp_path):
    """v2.31.3 takes every word of a master over into its copies. Such a copy is made anew
    like any other, and no proof is asked."""
    d = tmp_path / HOSTILE / "a"
    write_tiff(d / "x.tif", ONE)
    assert run(tmp_path, ENC, d, "--mode", "8", "--distance", "0", *FAST, *DELETE)[0] == 0
    assert com._jxl_says(d / "x.jxl").only
    tag(d / "x.jxl", "-XMP-dc:Relation+=jxlphoto-derived:long:200")
    assert marked(d / "x.jxl") and not com._jxl_says(d / "x.jxl").only


@needs_tools
def test_a_decode_worked_on_is_not_counted_where_nothing_is_marked(tmp_path):
    """The archive of a run that deleted nothing; the TIFF went by hand and came back."""
    d = tmp_path / HOSTILE / "a"
    write_tiff(d / "x.tif", ONE)
    go = (ENC, d, "--mode", "8", "--distance", "0", *FAST)
    assert run(tmp_path, *go)[0] == 0 and not marked(d / "x.jxl")
    (d / "x.tif").unlink()
    assert run(tmp_path, DEC, d, "--mode", "8")[0] == 0
    b2.rework(d / "x.tif", lambda a: a ** .8)
    rc, out = dry_then_real(tmp_path, *go, "--sync")
    assert rc == 0 and summary(out)["overwritten"] == 1 and not summary(out)["extras"].get(AGAIN), out[-3000:]


def test_what_was_written_over_is_counted_and_nothing_else(tmp_path):
    """Not what a later guard refused, what failed or was never reached, nor the same bytes."""
    g = load(ENC)._G
    src, other, out = tmp_path / "a.tif", tmp_path / "b.tif", tmp_path / "a.jxl"
    src.write_bytes(b"one"), other.write_bytes(b"two"), out.write_bytes(b"old")
    was, mine = com._packed_key(out), g._file_content_id(src)
    count = lambda sums, dry=False, was=was, gone=out: com._over_unproven(g, {"k": (src, gone, sums, was)}, dry=dry)
    assert count(()) == 0 and count((), dry=True) == 1          # it is still the old one
    assert count((), gone=tmp_path / "never.jxl") == 0
    out.write_bytes(b"new one")
    assert count(()) == 1
    assert count((mine,), dry=True) == 0 and count((g._file_content_id(other),), dry=True) == 1


# ------------------------------------------------ the line at the end, in the wizard and the window

def test_the_number_reaches_the_window_and_history():
    """The scripts' number, as the wizard prints it, read by the window; none is no line. A
    run that was made in two parts has the sum of both."""
    import jxl_photo as wizard
    from gui import memory, summary
    w = wizard.InteractiveMenu.__new__(wizard.InteractiveMenu)
    count = {"ok": 5, "overwritten": 5, "skipped": 0, "unreadable": 0, "errors": 0}
    rep = {"index": 1, "mode": 8, "source": "E:\\Scans", "state": "ok", "summary": count}
    for n in (0, 5):
        lines = w._build_manifest_summary_lines([rep], count, {com.SUMMARY_UNPROVEN: n}, [], [], [],
                                                1, 0, 0, False, False)
        text = "\n".join(x for x, _ in lines) + "\nENTRIES (full paths)\n  [1] mode 8 | ok | E:\\Scans\n"
        assert all(len(x) <= 80 for x, _ in lines) and text.count(AGAIN) == bool(n), text
        r = summary.read_summary(text)
        assert r.get("unproven", 0) == n and r["total"]["over"] == 5
        r = {"at": 1.0, "spent": 1, "exit": 0, "state": "ok", "folders": 1, "log": "", "said": [], **r}
        assert summary.say(r, 1) == "good"          # an edited scan is everyday
        for ran in (True, False):
            r["ran"], r["say"] = ran, "good"
            assert memory.of_step("SCANS", r, "E:\\").get("unproven", 0) == (n if ran else 0)


# ------------------------------------------------ a small one beside it

@needs_tools
@pytest.mark.parametrize("creator", ["", "My Program"])
def test_a_jxl_of_v2_18_or_older_is_exported(tmp_path, creator):
    """Its profile stands in CreatorTool, alone where the TIFF named no program. The export
    wrote its own name in its place, and since v2.31.3 the metadata check called that an error."""
    import base64
    from PIL import ImageCms
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    d, blob = tmp_path / HOSTILE / "a", "ICC:" + base64.b64encode(icc).decode()
    write_tiff(d / "x.tif", ONE)
    assert run(tmp_path, ENC, d, "--mode", "8", "--distance", "0.1", *FAST)[0] == 0
    (d / "x.tif").unlink()
    tag(d / "x.jxl", f"-XMP-xmp:CreatorTool={creator + ' | ' if creator else ''}{blob}",
        "-XMP-dc:Relation=jxlphoto-depth:16")
    for kind in ("png", "jpeg"):
        rc, out = run(tmp_path, TRA, d, tmp_path / kind, "--mode", "2", "--from-jxl", "--format", kind)
        assert rc == 0, out[-3000:]
        data = next((tmp_path / kind).glob("x.*")).read_bytes()
        assert b"ICC:" not in data and b"jxl_jpeg_transcoder<" not in data
        assert (b"My Program" in data) == bool(creator)
