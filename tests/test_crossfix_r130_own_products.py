"""Round 130's fix pass (2.31.3-dev5). #1138: a JPEG, PNG or TIFF this toolkit
made, beside what it was made from, is not "another photo". #1139: a decode to
PNG that deletes the JXL is no copy that follows its master: a name used again
is asked as everywhere."""
import pytest

from _r130_helpers import (A, B, DELETE, FAST, HOSTILE, OLD, dry_then_real, holds, needs_tools,
                           refused_photos, relation, run, set_date, summary, tag, write_jpeg,
                           write_png, write_tiff)

ENC, DEC, TRANS, RECOMP = ("jxl_tiff_encoder", "jxl_tiff_decoder", "jxl_jpeg_transcoder",
                           "jxl_recompressor")
TAKEN = "taken by another photo"
WRITE = {"tif": write_tiff, "png": write_png, "jpg": write_jpeg}
E1 = ("--effort", "1")
ARCHIVE = {"tif": (ENC, "--distance", "0.1", *FAST),
           "png": (TRANS, "--force-convert", "--distance", "0", *E1),
           "jpg": (TRANS, "--force-convert", "--distance", "0.5", *E1),
           "jbrd": (TRANS, "--force-transcode", *E1)}
PNG = ("--decode", "--force-convert", "--format", "png")


def master(tmp, kind, *args, taken=A):
    """0001.jxl made in place from a photo of that kind."""
    d = tmp / HOSTILE / "Photos"
    ending = "jpg" if kind == "jbrd" else kind
    WRITE[ending](d / f"0001.{ending}", 1, taken=taken)
    script, *how = ARCHIVE[kind]
    rc, out = run(tmp, script, d, "--mode", "8", *how, *args)
    assert rc == 0 and (d / "0001.jxl").exists(), out[-3000:]
    return d


def quiet(tmp, *args, times=2):
    """Exit 0 and nothing refused, again and again."""
    for _ in range(times):
        rc, out = run(tmp, *args, "--summary-json")
        assert rc == 0 and TAKEN not in out and not refused_photos(out), out[-3000:]
    return out


# ------------------------------------------------ #1138, the honest side

@needs_tools
@pytest.mark.parametrize("gone", [False, True], ids=["tiff_kept", "tiff_deleted"])
@pytest.mark.parametrize("mode", [(), ("--mode", "8")], ids=["no_option", "mode_8"])
def test_the_same_command_twice(tmp_path, mode, gone):
    """The defaults of both scripts: a JPEG of each master, then again."""
    d = tmp_path / HOSTILE / "Photos"
    for i in (1, 2):
        write_tiff(d / f"_DSC{i}.tif", i, taken=A)
    assert run(tmp_path, ENC, d, *mode, *FAST, *(DELETE if gone else ()))[0] == 0
    out = quiet(tmp_path, TRANS, d, *mode, times=3)
    assert len(list(d.glob("*.jpg"))) == 2 and summary(out)["skipped"] >= 2
    for how in ("--force-transcode", "--force-convert"):
        quiet(tmp_path, TRANS, d, *mode, how)
    assert all(holds(d / f"_DSC{i}.jxl") == i for i in (1, 2))


@needs_tools
@pytest.mark.parametrize("gone", [False, True], ids=["kept", "deleted"])
@pytest.mark.parametrize("kind", ["tif", "png", "jpg", "jbrd"])
def test_exports_beside_their_master(tmp_path, kind, gone):
    """Masters of every kind, a JPEG or a PNG beside each (alone: two sources
    of one JXL stop every run), unless the original has that name."""
    d = master(tmp_path, kind, *(DELETE if gone else ()))
    exports = [(".png", PNG), (".png", (*PNG, "--resize-long", "120")),
               (".jpg", ("--from-jxl",))]
    if kind == "jbrd":
        exports.pop()                       # bit-exact, no mark: its own route
    for ending, how in exports:
        if (d / f"0001{ending}").exists():
            continue                        # the original itself
        beside = [p.rename(tmp_path / p.name) for p in d.iterdir() if p.suffix in (".jpg", ".png")]
        quiet(tmp_path, TRANS, d, "--mode", "8", *how)
        before = (d / "0001.jxl").read_bytes()
        set_date(d / "0001.jxl", 60)
        for again in ("--force-convert",) + (("--force-transcode",) if ending == ".jpg" else ()):
            quiet(tmp_path, TRANS, d, "--mode", "8", again, times=1)
            quiet(tmp_path, TRANS, d, "--mode", "8", again, "--sync", times=1)
        assert (d / "0001.jxl").read_bytes() == before
        (d / f"0001{ending}").unlink()
        for p in beside:
            p.rename(d / p.name)


@needs_tools
@pytest.mark.parametrize("how", [(), ("--none",)], ids=["decode", "none"])
@pytest.mark.parametrize("kind", ["jpg", "jbrd"])
def test_a_tiff_decoded_from_the_jxl_of_a_jpeg(tmp_path, kind, how):
    """The encoder's side: that JXL "was made from 0001.jpg", or is a JPEG's
    archive, and the TIFF was made from the JXL. A TIFF that carries no mark
    is still refused."""
    d = master(tmp_path, kind)
    assert run(tmp_path, DEC, d, "--mode", "8", "--no-preview", *how)[0] == 0
    set_date(d / "0001.jxl", 60)
    before = (d / "0001.jxl").read_bytes()
    quiet(tmp_path, ENC, d, "--mode", "8", "--sync", *FAST)
    assert (d / "0001.jxl").read_bytes() == before
    write_tiff(d / "0001.tif", 1, taken=A)
    rc, out = run(tmp_path, ENC, d, "--mode", "8", "--sync", *FAST, "--summary-json")
    assert rc == 1 and refused_photos(out) == [str(d / "0001.tif")], out[-3000:]


@needs_tools
def test_a_renamed_folder_whose_records_were_mended(tmp_path):
    """The JXL records the new folder, its JPEG still the old one."""
    d = master(tmp_path, "tif")
    quiet(tmp_path, TRANS, d, "--mode", "8")
    new = d.with_name("改名 [2]")
    d.rename(new)
    assert run(tmp_path, ENC, new, "--mode", "8", "--restamp-moved")[0] == 0
    quiet(tmp_path, TRANS, new, "--mode", "8")
    quiet(tmp_path, TRANS, new, "--mode", "8", "--force-transcode")


@needs_tools
@pytest.mark.parametrize("ending", ["jpg", "png"])
def test_a_camera_s_own_file_of_another_photo_stays_refused(tmp_path, ending):
    """No mark of this toolkit in it: a photo without a JXL of its own."""
    d = master(tmp_path, "tif", *DELETE)
    WRITE[ending](d / f"0001.{ending}", 2, taken=None)
    how = "--force-transcode" if ending == "jpg" else "--force-convert"
    for args in ((), ("--mode", "8", how)):
        rc, out = run(tmp_path, TRANS, d, *args, "--summary-json")
        if rc != 2:                     # auto mode stops at the pair: nothing written
            assert rc == 1 and refused_photos(out) == [str(d / f"0001.{ending}")], out[-3000:]
    assert holds(d / "0001.jxl") == 1


@needs_tools
def test_an_export_of_another_time_is_said(tmp_path):
    """The mark does not silence the two times: the name was used again."""
    d = master(tmp_path, "tif")
    quiet(tmp_path, TRANS, d, "--mode", "8", "--from-jxl")
    (d / "0001.jxl").unlink()
    write_tiff(d / "0001.tif", 2, taken=B)
    assert run(tmp_path, ENC, d, "--mode", "8", *FAST)[0] == 0
    set_date(d / "0001.jxl", OLD)
    rc, out = run(tmp_path, TRANS, d, "--mode", "8", "--force-convert", "--summary-json")
    assert rc == 1 and refused_photos(out) == [str(d / "0001.jpg")], out[-3000:]


# ------------------------------------------------ #1139

def jxl(tmp, seed, taken, date):
    """0001.jxl of that photo moved into the folder of masters."""
    t, d = tmp / HOSTILE / "t", tmp / HOSTILE / "m"
    write_tiff(t / "0001.tif", seed, taken=taken)
    if (d / "0001.jxl").exists():
        (d / "0001.jxl").unlink()
    assert run(tmp, ENC, t, d, "--mode", "2", "--distance", "0", *FAST)[0] == 0
    set_date(d / "0001.jxl", date)
    return d


@needs_tools
@pytest.mark.parametrize("sync", ["--sync", "--overwrite"])
@pytest.mark.parametrize("times", [(A, B), (None, None), (None, B), (A, None)],
                         ids=["two_times", "none", "first_none", "second_none"])
def test_a_png_that_is_the_only_copy(tmp_path, times, sync):
    """JXL to 16-bit PNG, the JXL deleted, its name used again."""
    out_dir = tmp_path / HOSTILE / "png"
    d = jxl(tmp_path, 1, times[0], OLD)
    go = (TRANS, d, out_dir, "--mode", "2", *PNG, sync)
    assert dry_then_real(tmp_path, *go, *DELETE)[0] == 0 and not (d / "0001.jxl").exists()
    png = out_dir / "0001.png"
    jxl(tmp_path, 2, times[1], 60)
    before = png.read_bytes()
    rc, out = dry_then_real(tmp_path, *go, *DELETE)
    assert rc == 1 and refused_photos(out) == [str(d / "0001.jxl")], out[-3000:]
    assert png.read_bytes() == before and holds(png) == 1
    assert ("show another scene" if times == (A, B) else "nor the same picture") in out
    rc, out = run(tmp_path, *go, *DELETE, "--undated-other-scene", "replace", "--summary-json")
    if times == (A, B):                 # the switch does not touch two times
        assert rc == 1 and png.read_bytes() == before, out[-3000:]
    else:
        assert rc == 0 and "written over: " in out and holds(png) == 2, out[-3000:]


@needs_tools
def test_the_same_photo_decoded_again(tmp_path):
    """Its clock corrected, dated since, or as it was: goes through, deleted.
    Without a delete a PNG follows its master, whatever it shows."""
    out_dir = tmp_path / HOSTILE / "png"
    for old, new in ((A, A), (A, B), (None, B), (None, None)):
        d = jxl(tmp_path, 1, old, OLD)
        go = (TRANS, d, out_dir, "--mode", "2", *PNG, "--sync")
        assert run(tmp_path, *go, *DELETE)[0] == 0
        jxl(tmp_path, 1, new, 60)
        rc, out = dry_then_real(tmp_path, *go, *DELETE)
        assert rc == 0 and not (d / "0001.jxl").exists(), (old, new, out[-3000:])
        (out_dir / "0001.png").unlink()
    d = jxl(tmp_path, 1, A, OLD)
    assert run(tmp_path, *go)[0] == 0
    jxl(tmp_path, 2, B, 60)
    rc, out = dry_then_real(tmp_path, *go)
    assert rc == 0 and "comparing the pictures" not in out and holds(out_dir / "0001.png") == 2


@needs_tools
@pytest.mark.parametrize("fmt", [("--format", "jpeg"), ("--format", "png", "--bit-depth", "8")],
                         ids=["jpeg", "png8"])
@pytest.mark.parametrize("sync", ["--sync", "--overwrite"])
def test_a_copy_that_never_lets_its_jxl_go(tmp_path, fmt, sync):
    """Round 131 (the re-check of dev5, minor 4): --delete-source does nothing
    in such a run, so the copy follows its master, whatever it shows. (The
    other side, a 16-bit PNG, is test_a_png_that_is_the_only_copy.)"""
    out_dir = tmp_path / HOSTILE / "copies"
    d = jxl(tmp_path, 1, None, OLD)
    go = (TRANS, d, out_dir, "--mode", "2", "--from-jxl", *fmt, sync)
    assert run(tmp_path, *go)[0] == 0
    copy, = out_dir.glob("0001.*")
    jxl(tmp_path, 2, None, 60)
    for more in (("--dry-run",), ()):
        rc, out = run(tmp_path, *go, *DELETE, *more)
        assert rc == 0 and "comparing the pictures" not in out and TAKEN not in out, out[-3000:]
    assert holds(copy) == 2 and (d / "0001.jxl").exists()
    # Two times and up to date: still another photo, or a clock.
    jxl(tmp_path, 1, A, OLD)
    tag(copy, "-ExifIFD:DateTimeOriginal=" + B)
    if sync == "--sync":
        rc, out = run(tmp_path, *go, *DELETE)
        assert rc == 1 and "NOT CONVERTED: 1 JXL(s)" in out, out[-3000:]
        assert "Both files of each stay as they are" in out


@needs_tools
def test_a_png_of_another_path_is_the_guard_s(tmp_path):
    """Two folders into one: refused by the record, in the words it had."""
    out_dir = tmp_path / HOSTILE / "png"
    first = jxl(tmp_path, 1, None, OLD)
    go = ("--mode", "2", *PNG, "--sync", *DELETE)
    assert run(tmp_path, TRANS, first, out_dir, *go)[0] == 0
    second = jxl(tmp_path, 2, None, 60).rename(tmp_path / HOSTILE / "other")
    rc, out = run(tmp_path, TRANS, second, out_dir, *go)
    assert rc == 1 and "REFUSING 1 file(s)" in out and TAKEN not in out, out[-3000:]
    assert holds(out_dir / "0001.png") == 1 and (second / "0001.jxl").exists()
    assert any(t.startswith("jxlphoto-src:") for t in relation(out_dir / "0001.png"))
