#!/usr/bin/env python3
"""3.0.0-dev1 (K1): a dry run says how many existing outputs the real run would
replace, in the text and as `overwritten` of --summary-json (it was always 0).

Every row: the dry run, then the real run of the same command line on the same
files; both must give the same number, and the dry run changes no file. Real
codecs, in a folder with Japanese, brackets, a space and a %.
"""
import hashlib
import json
import re
import shutil

import pytest
import tifffile

from _r128_helpers import HOSTILE, dated, env, load, needs_tools, run, summary, tag
from _r130_helpers import DELETE, FAST, scene, write_jpeg, write_png, write_tiff

pytestmark = needs_tools
T = "2024:01:01 10:00:00"
SAID = re.compile(r"Dry run: (\d+) of the outputs would REPLACE the one that is there now\.")


def tree(root):
    return {str(f.relative_to(root)): (hashlib.md5(f.read_bytes()).hexdigest(),
                                       f.stat().st_mtime_ns)
            for f in root.rglob("*") if f.is_file()}


def both(tmp, script, *args, code=0):
    """(dry, real) summaries of one command line."""
    lib = tmp / HOSTILE
    before = tree(lib)
    rc, out = run(tmp, script, *args, "--summary-json", "--dry-run")
    assert rc == 0, out[-3000:]
    assert tree(lib) == before, "a dry run changed a file"
    dry = summary(out)
    said = [int(n) for n in SAID.findall(out)]
    assert sum(said) == dry["overwritten"] and 0 not in said, out[-3000:]
    rc, out = run(tmp, script, *args, "--summary-json")
    assert rc == code, out[-3000:]
    return dry, summary(out)


def same(dry, real, replaced, written):
    assert (dry["overwritten"], real["overwritten"]) == (replaced, replaced), (dry, real)
    assert (dry["ok"], real["ok"]) == (written, written), (dry, real)


def make(tmp, script, *args):
    rc, out = run(tmp, script, *args)
    assert rc == 0, out[-3000:]


@pytest.fixture
def lib(tmp_path):
    d = tmp_path / HOSTILE
    (d / "in").mkdir(parents=True)
    return d


def tiffs(lib):
    """Six TIFFs whose JXLs are there (one of two pages), then what happens to them."""
    a = lib / "in"
    for n in range(1, 6):
        write_tiff(a / f"写真 ({n}).tif", n, taken=T)
    p = scene(6)
    with tifffile.TiffWriter(a / "two.tif") as t:
        for x in (p, p[::-1]):
            t.write((x * 65535).astype("uint16"), photometric="rgb", software="Capture One",
                    metadata=None)
    return a


def test_encoder(tmp_path, lib):
    a, out = tiffs(lib), lib / "out"
    args = (a, out, "--mode", "2", *FAST)
    same(*both(tmp_path, "jxl_tiff_encoder", *args), 0, 7)
    same(*both(tmp_path, "jxl_tiff_encoder", *args, "--sync"), 0, 0)
    write_tiff(a / "写真 (1).tif", scene(1) * .97, taken=T, date=60)       # exported again
    dated(a / "写真 (2).tif", 60)                                            # only its date
    write_tiff(a / "写真 (3).tif", 9, taken="2024:06:01 12:00:00", date=60)  # another photo
    (out / "写真 (4).jxl").unlink()                                          # new
    dated(a / "two.tif", 60)
    with tifffile.TiffFile(a / "two.tif") as t:
        two = [(x.asarray() * .97).astype("uint16") for x in t.pages]
    with tifffile.TiffWriter(a / "two.tif") as t:
        for x in two:
            t.write(x, photometric="rgb", software="Capture One", metadata=None)
    dated(a / "two.tif", 60)                                                 # both its pages
    same(*both(tmp_path, "jxl_tiff_encoder", *args, "--sync", code=1), 3, 4)
    # nothing asked: what exists stays
    same(*both(tmp_path, "jxl_tiff_encoder", *args, code=1), 0, 0)
    same(*both(tmp_path, "jxl_tiff_encoder", *args, "--overwrite", code=1), 6, 6)


def test_decoder(tmp_path, lib):
    a, jxl, out = tiffs(lib), lib / "jxl", lib / "tif"
    make(tmp_path, "jxl_tiff_encoder", a, jxl, "--mode", "2", *FAST)
    args = (jxl, out, "--mode", "2", "--workers", "2")
    dry, real = both(tmp_path, "jxl_tiff_decoder", *args)
    same(dry, real, 0, 6)
    for f in jxl.glob("*.jxl"):
        dated(f, 60)                                       # every JXL newer than its TIFF
    dated(jxl / "写真 (4).jxl", -60)                       # but this one
    shutil.copy2(a / "写真 (2).tif", out / "写真 (2).tif")  # an original master: refused
    t3 = out / "写真 (3).tif"                              # retouched, its marks kept: refused
    px = tifffile.imread(t3, key=0)
    px[:40] //= 2
    plain = tmp_path / "plain.tif"                          # (an option's value: a name in ASCII)
    shutil.copy2(t3, plain)
    tifffile.imwrite(lib / "px.tif", px, photometric="rgb", metadata=None)
    tag(lib / "px.tif", "-tagsFromFile", str(plain), "-XMP:all>XMP:all")
    shutil.move(lib / "px.tif", t3)
    assert load("jxl_tiff_decoder")._decoded_tiff_edited(t3)
    (out / "写真 (5).tif").unlink()
    dry, real = both(tmp_path, "jxl_tiff_decoder", *args, "--sync")
    assert dry["overwritten"] == real["overwritten"] == 2, (dry, real)     # (1) and two.tif
    dry, real = both(tmp_path, "jxl_tiff_decoder", *args, "--overwrite")
    same(dry, real, 6, 6)
    # a run that deletes never replaces a TIFF without marks
    shutil.copy2(a / "写真 (2).tif", out / "写真 (2).tif")
    dry, real = both(tmp_path, "jxl_tiff_decoder", *args, "--overwrite", *DELETE,
                     code=1)
    assert dry["overwritten"] == real["overwritten"] == 5, (dry, real)


@pytest.mark.parametrize("newer", ("tif", "jxl"))
def test_a_decode_that_would_be_refused_is_not_ok(tmp_path, lib, newer):
    """The ordinary folder with TIFF and JXL side by side: 3 to do for ever, said
    the dry run, and the real run did none."""
    for n in (1, 2, 3):
        write_tiff(lib / "in" / f"{n}.tif", n)
    make(tmp_path, "jxl_tiff_encoder", lib / "in", "--mode", "0", *FAST)
    (lib / "in" / "3.tif").unlink()
    for n in (1, 2):
        dated(lib / "in" / f"{n}.{newer}", 60)
    dry, real = both(tmp_path, "jxl_tiff_decoder", lib / "in", "--mode", "0", "--sync")
    label = "Refused (existing TIFF is an original master)"
    assert (dry["ok"], dry["skipped"], dry["errors"], dry["extras"].get(label)) == \
        (real["ok"], real["skipped"], real["errors"], real["extras"].get(label)) == (1, 0, 0, 2)
    rc, out = run(tmp_path, "jxl_tiff_decoder", lib / "in", "--mode", "0", "--overwrite",
                  "--dry-run", "--summary-json", *DELETE)
    assert rc == 0 and summary(out)["ok"] == 1, out[-2000:]
    assert "Dry run: 2 output(s) would be REFUSED" in out


def test_recompressor(tmp_path, lib):
    a, jxl, out = tiffs(lib), lib / "jxl", lib / "small"
    make(tmp_path, "jxl_tiff_encoder", a, jxl, "--mode", "2", *FAST)
    # an archive of a JPEG: copied, not encoded again
    write_jpeg(lib / "jpg" / "j.jpg", 7, taken=T)
    make(tmp_path, "jxl_jpeg_transcoder", lib / "jpg", jxl, "--mode", "2", "--workers", "1",
         "--effort", "1", "--force-transcode")
    args = (jxl, out, "--mode", "2", "--distance", "2", "--jbrd-policy", "copy", *FAST)
    same(*both(tmp_path, "jxl_recompressor", *args), 0, 8)
    same(*both(tmp_path, "jxl_recompressor", *args, "--sync"), 0, 0)
    for n in ("写真 (1).jxl", "写真 (2).jxl", "j.jxl"):
        dated(jxl / n, 60)
    (out / "写真 (2).jxl").unlink()
    same(*both(tmp_path, "jxl_recompressor", *args, "--sync"), 2, 3)
    same(*both(tmp_path, "jxl_recompressor", *args, "--overwrite"), 8, 8)


def test_recompressor_in_place(tmp_path, lib):
    """In place the source is what goes: no `overwritten`, in the dry run as in
    the real one, but never without a word."""
    a, jxl = tiffs(lib), lib / "jxl"
    make(tmp_path, "jxl_tiff_encoder", a, jxl, "--mode", "2", *FAST)
    args = (jxl, "--mode", "8", "--distance", "2", "--delete-confirm-off", *FAST)
    rc, out = run(tmp_path, "jxl_recompressor", *args, "--summary-json", "--dry-run")
    dry = summary(out)
    assert rc == 0 and "Dry run: 7 JXL(s) would be REPLACED in place" in out, out[-3000:]
    assert dry["extras"]["replaced in place"] == 7 and not SAID.search(out)
    rc, out = run(tmp_path, "jxl_recompressor", *args, "--summary-json")
    same(dry, summary(out), 0, 7)


def test_transcoder_archives(tmp_path, lib):
    a, out = lib / "in", lib / "out"
    for n in range(1, 5):
        write_jpeg(a / f"写真 ({n}).jpg", n, taken=T)
    args = (a, out, "--mode", "2", "--workers", "2", "--effort", "1", "--force-transcode")
    same(*both(tmp_path, "jxl_jpeg_transcoder", *args), 0, 4)
    dated(a / "写真 (1).jpg", 60)          # (other bytes would be another JPEG: refused)
    (out / "写真 (2).jxl").unlink()
    same(*both(tmp_path, "jxl_jpeg_transcoder", *args, "--sync"), 1, 2)
    same(*both(tmp_path, "jxl_jpeg_transcoder", *args, "--overwrite"), 4, 4)


def test_transcoder_exports(tmp_path, lib):
    a, jxl, out = tiffs(lib), lib / "jxl", lib / "jpg"
    (a / "two.tif").unlink()
    make(tmp_path, "jxl_tiff_encoder", a, jxl, "--mode", "2", *FAST)
    args = (jxl, out, "--mode", "2", "--workers", "2", "--force-convert", "--format", "jpeg")
    same(*both(tmp_path, "jxl_jpeg_transcoder", *args), 0, 5)
    for n in (1, 2, 3):
        dated(jxl / f"写真 ({n}).jxl", 60)
    b = bytearray((out / "写真 (3).jpg").read_bytes())      # retouched, its marks kept
    b[-30] ^= 1
    (out / "写真 (3).jpg").write_bytes(b)
    (out / "写真 (5).jpg").unlink()
    same(*both(tmp_path, "jxl_jpeg_transcoder", *args, "--sync", code=1), 2, 3)
    same(*both(tmp_path, "jxl_jpeg_transcoder", *args, "--overwrite"), 5, 5)


def test_transcoder_auto(tmp_path, lib):
    """The auto run adds up its groups: JPEGs and PNGs in, one of each replaced."""
    a, out = lib / "in", lib / "out"
    for n in (1, 2):
        write_jpeg(a / f"j{n}.jpg", n, taken=T)
        write_png(a / f"p{n}.png", n + 2, taken=T)
    args = (a, out, "--mode", "2", "--workers", "2", "--effort", "1")
    same(*both(tmp_path, "jxl_jpeg_transcoder", *args), 0, 4)
    dated(a / "j1.jpg", 60)
    write_png(a / "p1.png", scene(3) * .97, taken=T, date=60)
    same(*both(tmp_path, "jxl_jpeg_transcoder", *args, "--sync"), 2, 2)


def test_a_dry_run_ends_0_whatever_would_be_refused(tmp_path, lib):
    """The automatic mode ended 1 where the same photo gave 0 by the other route."""
    write_jpeg(lib / "in" / "a.jpg", 1, T)
    write_tiff(lib / "other" / "a.tif", 2)
    make(tmp_path, "jxl_tiff_encoder", lib / "other", lib / "in" / "converted_jxl",
         "--mode", "0", *FAST)
    for route in ((), ("--force-transcode",)):
        rc, out = run(tmp_path, "jxl_jpeg_transcoder", lib / "in", "--mode", "1", "--overwrite",
                      *route, "--dry-run", "--summary-json")
        assert (rc, summary(out)["errors"]) == (0, 1), (route, out[-2500:])


def test_the_wizard_shows_it_in_the_ovw_column(tmp_path, lib):
    """A folder list's dry run: the number stands in the row and in the total."""
    import subprocess
    import sys

    from _r128_helpers import SCRIPTS
    a = tiffs(lib)
    make(tmp_path, "jxl_tiff_encoder", a, "--mode", "1", *FAST)
    (lib / "l.csv").write_text("Source,Destination,Mode,Direction\nin,,1,tiff2jxl\n",
                               encoding="utf-8")
    home = tmp_path / "home"
    home.mkdir()
    (home / ".jxl_tools_config.json").write_text(json.dumps({"presets": {"P": {
        "last_input_dir": str(lib), "last_output_mode": "99",
        "last_manifest_path": str(lib / "l.csv"), "last_origin_format": "tiff",
        "last_dest_format": "jxl", "last_conversion_type": "jxl_tiff_encoder",
        "last_workers": 2, "last_advanced_options": {}}}}), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_photo.py"), "--run-preset", "P",
                        "--overwrite", "--dry-run"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=600,
                       env={**env(tmp_path), "USERPROFILE": str(home), "HOME": str(home)})
    assert r.returncode == 0, r.stdout[-3000:]
    assert re.search(r"^  TOTAL files +7 +7 +0 +0 +0\s*$", r.stdout, re.M), r.stdout[-3000:]


def test_a_sync_calls_new_files_new(tmp_path, lib):
    """The first run into an empty folder said "6 reconverted ... TIFFs newer than
    their existing JXL", though there was none."""
    a, jxl, out = lib / "in", lib / "jxl", lib / "tif"
    for n in (1, 2, 3):
        write_tiff(a / f"写真 ({n}).tif", n, taken=T)

    def sync(script, *args):
        rc, said = run(tmp_path, script, *args, "--mode", "2", "--sync")
        assert rc == 0, said[-3000:]
        return re.search(r"SYNC done: .*", said)[0].strip()
    enc, dec = ("jxl_tiff_encoder", a, jxl, *FAST), ("jxl_tiff_decoder", jxl, out)
    for line in (enc, dec):
        assert sync(*line) == "SYNC done: 3 new | 0 reconverted | 0 up to date | 0 errors"
    write_tiff(a / "写真 (2).tif", scene(2) * .8, taken=T)       # worked on again
    dated(a / "写真 (2).tif", 60)
    write_tiff(a / "写真 (4).tif", 4, taken=T)
    for line in (enc, dec):
        assert sync(*line) == "SYNC done: 1 new | 1 reconverted | 2 up to date | 0 errors"
