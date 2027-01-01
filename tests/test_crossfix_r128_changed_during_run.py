"""Round 128 (2.31.3-dev1): a photo saved again while the run reads it.

#1114, the transcoder: a JPEG or PNG saved during its encode was archived in
its old version with a newer date, exit 0, and every later sync called it up
to date. #1116, the encoder: a TIFF saved again between the page analysis and
its conversion, now with SubIFD images, was deleted. REAL cjxl, djxl and
ExifTool; the runs are in this process, with a hook that saves the file at the
moment the test is about. Every test whose name is not in SAME fails against
v2.31.2 (JXLPHOTO_SCRIPTS_UNDER_TEST)."""
import os
import shutil

import imagecodecs
import numpy as np
import pytest
import tifffile

import _r128_helpers as h
from _r128_helpers import HOSTILE, NAME, needs_tools


@pytest.fixture
def place(tmp_path, monkeypatch):
    d = tmp_path / HOSTILE
    d.mkdir()
    (tmp_path / "appdata").mkdir()
    for k, v in {"JXLPHOTO_LOG_DIR": tmp_path / "logs", "APPDATA": tmp_path / "appdata",
                 "JXLPHOTO_JXL_THUMB": "0"}.items():
        monkeypatch.setenv(k, str(v))
    return d


def _main(mod, monkeypatch, capsys, *argv):
    """(exit code, output) of one run in this process."""
    capsys.readouterr()
    monkeypatch.setattr("sys.argv", [f"{mod.__name__}.py", *[str(a) for a in argv]])
    try:
        mod.main()
        rc = 0
    except SystemExit as e:
        rc = e.code or 0
    got = capsys.readouterr()
    return rc, got.out + got.err


# --- #1114: the transcoder ---
def _write(p, seed, dust=False):
    a = (h.picture(seed, 300, 420) >> 8).astype(np.uint8)
    if dust:
        a[100:104, 100:104] = 255
    p.write_bytes(imagecodecs.jpeg_encode(a, level=95) if p.suffix == ".jpg"
                  else imagecodecs.png_encode(a))


ROUTES = {"lossless": (".jpg", ["--from-jpeg"]),
          "convert_jpeg": (".jpg", ["--from-jpeg", "--force-convert", "--distance", "0.5"]),
          "convert_png": (".png", ["--force-convert", "--distance", "0.5"]),
          "convert_png_lossless": (".png", ["--force-convert", "--distance", "0"])}


def _hook(monkeypatch, tr, moment, act):
    """`act` runs once: "during" = right after cjxl read the file; "before" =
    after its MD5 (or the run's first look at it), before cjxl; "staged" =
    after the whole encode, before the folder leaves staging."""
    done = []

    def once():
        if not done:
            done.append(1)
            act()
    if moment in ("during", "before"):
        real = tr._run_captured

        def run(cmd, *a, **k):
            mine = "cjxl" in str(cmd[0]) and len(cmd) > 2
            if mine and moment == "before":
                once()
            r = real(cmd, *a, **k)
            if mine and moment == "during":
                once()
            return r
        monkeypatch.setattr(tr, "_run_captured", run)
    else:
        real_move = tr._promote_from_staging

        def move(*a, **k):
            once()
            return real_move(*a, **k)
        monkeypatch.setattr(tr, "_promote_from_staging", move)
    return done


def _lines(d):
    """The checksum lines filed anywhere under the folder."""
    return [ln for p in d.rglob("checksums.md5")
            for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


@needs_tools
@pytest.mark.parametrize("staging", [False, True])
@pytest.mark.parametrize("moment", ["before", "during"])
@pytest.mark.parametrize("edit", ["other", "dust"])
@pytest.mark.parametrize("route", sorted(ROUTES))
def test_saved_while_it_is_encoded(place, tmp_path, monkeypatch, capsys, route, edit, moment,
                                   staging):
    ext, flags = ROUTES[route]
    tr = h.load("jxl_jpeg_transcoder")
    p = place / f"{NAME}{ext}"
    _write(p, 1)
    h.dated(p, -9999)
    opts = ["--mode", "3", "--workers", "1", "--effort", "1", *flags]
    stg = tmp_path / "stg"
    with monkeypatch.context() as m:
        done = _hook(m, tr, moment, lambda: _write(p, 1 if edit == "dust" else 2, edit == "dust"))
        rc, log = _main(tr, monkeypatch, capsys, place, *opts,
                        *(["--staging", stg] if staging else []))
    assert done and rc == 1, log[-3000:]
    assert "the source changed while it was being encoded" in log, log[-3000:]
    assert not list(place.rglob("*.jxl")) and not _lines(place)
    assert not [x for x in tmp_path.rglob("*.tmp")]
    assert not stg.exists() or not list(stg.rglob("*.jxl"))
    # The next run archives the new version.
    rc, log = _main(tr, monkeypatch, capsys, place, *opts, "--sync")
    assert rc == 0, log[-3000:]
    j = next(place.rglob("*.jxl"))
    want = (h.picture(1 if edit == "dust" else 2, 300, 420) >> 8).astype(int)
    if edit == "dust":
        want[100:104, 100:104] = 255
    assert np.abs(imagecodecs.jpegxl_decode(j.read_bytes()).astype(int)[..., :3] - want).mean() < 6
    rc, log = _main(tr, monkeypatch, capsys, place, *opts, "--sync")
    assert rc == 0 and "SKIP (up to date)" in log


@needs_tools
@pytest.mark.parametrize("staging", [False, True])
def test_only_files_that_arrived_get_a_checksum_line(place, tmp_path, monkeypatch, capsys,
                                                     staging):
    """Several JPEGs in one folder, one of them saved during its encode."""
    tr = h.load("jxl_jpeg_transcoder")
    for i in range(3):
        _write(place / f"{i} {NAME}.jpg", i)
        h.dated(place / f"{i} {NAME}.jpg", -9999)
    p = place / f"1 {NAME}.jpg"
    real = tr._run_captured

    def run(cmd, *a, **k):
        r = real(cmd, *a, **k)
        if "cjxl" in str(cmd[0]) and any(str(x) == str(p) for x in cmd):
            _write(p, 7)
        return r
    monkeypatch.setattr(tr, "_run_captured", run)
    rc, log = _main(tr, monkeypatch, capsys, place, "--mode", "3", "--workers", "2", "--effort",
                    "1", "--from-jpeg", *(["--staging", tmp_path / "stg"] if staging else []))
    assert rc == 1, log[-3000:]
    assert sorted(x.name for x in place.rglob("*.jxl")) == [f"0 {NAME}.jxl", f"2 {NAME}.jxl"]
    lines = _lines(place)
    assert lines and not [ln for ln in lines if f"1 {NAME}" in ln], lines


@needs_tools
def test_an_archive_already_there_stays(place, monkeypatch, capsys):
    """SAME: refused before too (A-017)."""
    tr = h.load("jxl_jpeg_transcoder")
    p = place / f"{NAME}.jpg"
    _write(p, 1)
    h.dated(p, -9999)
    opts = [place, "--mode", "8", "--workers", "1", "--effort", "1", "--force-convert",
            "--distance", "0.5"]
    rc, log = _main(tr, monkeypatch, capsys, *opts)
    j = p.with_suffix(".jxl")
    b = j.read_bytes()
    _write(p, 2)
    h.dated(p, 30)
    with monkeypatch.context() as m:
        _hook(m, tr, "during", lambda: _write(p, 3))
        rc, log = _main(tr, monkeypatch, capsys, *opts, "--sync")
    assert rc == 1 and j.read_bytes() == b, log[-3000:]


@needs_tools
@pytest.mark.parametrize("staging", [False, True])
def test_gone_during_a_lossless_encode(place, tmp_path, monkeypatch, capsys, staging):
    """Its JXL may be the only copy now: kept, and said."""
    tr = h.load("jxl_jpeg_transcoder")
    p = place / f"{NAME}.jpg"
    _write(p, 1)
    _hook(monkeypatch, tr, "during", p.unlink)
    rc, log = _main(tr, monkeypatch, capsys, place, "--mode", "3", "--from-jpeg", "--workers",
                    "1", "--effort", "1", *(["--staging", tmp_path / "stg"] if staging else []))
    assert rc == 0 and len(list(place.rglob("*.jxl"))) == 1, log[-3000:]
    assert "The source disappeared while it was being encoded; its JXL is kept" in log


@needs_tools
def test_gone_during_a_convert(place, monkeypatch, capsys):
    """SAME: an error, no JXL (its metadata cannot be compared)."""
    tr = h.load("jxl_jpeg_transcoder")
    p = place / f"{NAME}.png"
    _write(p, 1)
    _hook(monkeypatch, tr, "during", p.unlink)
    rc, log = _main(tr, monkeypatch, capsys, place, "--mode", "3", "--force-convert",
                    "--distance", "0.5", "--workers", "1", "--effort", "1")
    assert rc == 1 and not list(place.rglob("*.jxl")), log[-3000:]


@needs_tools
def test_saved_after_its_encode_before_staging_is_left(place, tmp_path, monkeypatch, capsys):
    """SAME: its JXL is older than the JPEG, so the next sync sees it."""
    tr = h.load("jxl_jpeg_transcoder")
    p = place / f"{NAME}.jpg"
    _write(p, 1)
    h.dated(p, -9999)

    def save():
        _write(p, 2)
        h.dated(p, 2)
    opts = [place, "--mode", "3", "--from-jpeg", "--workers", "1", "--effort", "1"]
    with monkeypatch.context() as m:
        done = _hook(m, tr, "staged", save)
        rc, log = _main(tr, monkeypatch, capsys, *opts, "--staging", tmp_path / "stg")
    assert done and rc == 0, log[-3000:]
    j = next(place.rglob("*.jxl"))
    assert j.stat().st_mtime < p.stat().st_mtime
    rc, log = _main(tr, monkeypatch, capsys, *opts, "--sync")
    assert "SKIP (up to date)" not in log


# --- #1116: the encoder ---
def _tiff(p, kind):
    a = h.picture(1)
    with tifffile.TiffWriter(p) as w:
        if kind == "page":
            w.write(a, photometric="rgb")
            w.write(h.picture(9), photometric="rgb")
        elif kind == "layers":
            w.write(a, photometric="rgb",
                    extratags=[(37724, 7, 4000, b"8BIMLayr" + b"x" * 3992, True)])
        elif kind == "subifd":
            w.write(a, photometric="rgb", subifds=1)
            w.write(h.picture(9), photometric="rgb")
        else:
            w.write(h.picture(7) if kind == "pixels" else a, photometric="rgb")


def _saved_after_the_analysis(place, monkeypatch, capsys, kind, *flags, delete=True):
    """A run whose TIFF is saved again while it asks about the delete."""
    enc = h.load("jxl_tiff_encoder")
    t = place / f"{NAME}.tif"
    _tiff(t, "plain")
    h.dated(t, -9999)

    def save(*a, **k):
        if kind != "nothing":
            _tiff(t, kind)
        return True
    with monkeypatch.context() as m:
        m.setattr(enc, "confirm_deletion_tiff", save)
        if not delete:      # no question to answer: at the plan's last step
            real = enc._log_master_limit_plan
            m.setattr(enc, "_log_master_limit_plan", lambda *a: (save(), real(*a))[1])
        rc, log = _main(enc, monkeypatch, capsys, place, "--mode", "8", "--distance", "0",
                        "--workers", "2", "--no-preflight", "--effort", "1", *flags,
                        *(["--delete-source"] if delete else []))
    return enc, t, rc, log


@needs_tools
def test_now_with_subifd_images(place, monkeypatch, capsys):
    _e, t, rc, log = _saved_after_the_analysis(place, monkeypatch, capsys, "subifd")
    assert t.exists(), log[-3000:]
    assert "changed since this run read it" in log


@needs_tools
def test_now_with_other_pixels(place, monkeypatch, capsys):
    enc, t, rc, log = _saved_after_the_analysis(place, monkeypatch, capsys, "pixels")
    assert t.exists() and "changed since this run read it" in log, log[-3000:]
    # Its JXL holds the new version: the next run deletes it.
    h.dated(t, -60)
    monkeypatch.setattr(enc, "confirm_deletion_tiff", lambda *a: True)
    rc, log = _main(enc, monkeypatch, capsys, place, "--mode", "8", "--distance", "0",
                    "--workers", "1", "--no-preflight", "--effort", "1", "--delete-source",
                    "--delete-skipped")
    assert rc == 0 and not t.exists(), log[-3000:]


@needs_tools
@pytest.mark.parametrize("kind", ["page", "layers"])
def test_now_with_a_page_or_layers(place, monkeypatch, capsys, kind):
    """Kept before too; the message names the cause now."""
    _e, t, rc, log = _saved_after_the_analysis(place, monkeypatch, capsys, kind)
    assert rc == 1 and t.exists(), log[-3000:]
    assert "the TIFF changed after this run looked at it" in log and "run again" in log
    assert "please report" not in log


@needs_tools
def test_nothing_changed(place, monkeypatch, capsys):
    """SAME."""
    _e, t, rc, log = _saved_after_the_analysis(place, monkeypatch, capsys, "nothing")
    assert rc == 0 and not t.exists(), log[-3000:]


@needs_tools
def test_without_a_delete_the_new_version_is_archived(place, monkeypatch, capsys):
    """SAME (#699's S8)."""
    _e, t, rc, log = _saved_after_the_analysis(place, monkeypatch, capsys, "pixels", delete=False)
    assert rc == 0 and t.exists(), log[-3000:]
    got = imagecodecs.jpegxl_decode(t.with_suffix(".jxl").read_bytes())
    assert np.array_equal(got, h.picture(7))


@needs_tools
def test_a_second_run_in_the_process_does_not_see_the_first_one_s_dates(place, tmp_path,
                                                                        monkeypatch, capsys):
    """--serve runs main() again and again: a TIFF rewritten between two jobs
    is judged by the second job's own look at it."""
    enc = h.load("jxl_tiff_encoder")
    t = place / f"{NAME}.tif"
    opts = [place, "--mode", "8", "--distance", "0", "--workers", "1", "--no-preflight",
            "--effort", "1"]
    _tiff(t, "plain")
    h.dated(h.shot(t), -9999)
    rc, log = _main(enc, monkeypatch, capsys, *opts)
    assert rc == 0, log[-3000:]
    _tiff(t, "pixels")                          # (a camera's photo: one without a time is asked for a proof)
    h.dated(h.shot(t), 30)
    monkeypatch.setattr(enc, "confirm_deletion_tiff", lambda *a: True)
    rc, log = _main(enc, monkeypatch, capsys, *opts, "--sync", "--delete-source")
    assert rc == 0 and not t.exists(), log[-3000:]
    assert os.path.exists(t.with_suffix(".jxl")) and shutil.which("cjxl")
