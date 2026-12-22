"""Round 130's fix pass (2.31.3-dev5). #1138: a JPEG, PNG or TIFF this toolkit
made, beside what it was made from, is not "another photo". #1139: a decode to
PNG that deletes the JXL is no copy that follows its master: a name used again
is asked as everywhere."""
import pytest

from _r130_helpers import (A, B, DELETE, FAST, HOSTILE, OLD, dry_then_real, holds, needs_tools,
                           refused_photos, relation, run, set_date, summary, write_jpeg,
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
