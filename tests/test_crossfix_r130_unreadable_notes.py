"""Round 130 (2.31.3-dev4), #1134: a TIFF whose camera maker note ExifTool
cannot read is kept. Its JXL holds the note as stored, but a TIFF comes back
from it with --exiftool-ignore-minor only, or not at all."""
import subprocess

import pytest

from _r129_helpers import (FIXTURES, Round, jxl_note, needs_tools, notes_of, own, page, relation,
                           tiff)
from _r130_helpers import DELETE, FAST, OLD, run, set_date, write_tiff

MARK = "jxlphoto-leftout:metadata:maker-note-unreadable"
MAKES = ("EPSON", "Canon", None)


def _nuls():
    return b"\0" * 64


UNREADABLE = {"damaged": "damaged", "another_program_s": "blob", "nothing_but_nuls": _nuls()}


@needs_tools
@pytest.mark.parametrize("make", MAKES, ids=str)
@pytest.mark.parametrize("kind", sorted(UNREADABLE))
def test_a_note_exiftool_cannot_read_keeps_the_tiff(tmp_path, kind, make):
    """The JXL holds the note as stored, says so once, and the TIFF stays, in
    this run and in the next ones."""
    r = Round(tmp_path, {"scan": tiff([page(make, UNREADABLE[kind])])})
    assert r.archive() == 0, r.out[-3000:]
    assert (r.src / "scan.tif").exists()
    assert "Maker note as stored | scan" in r.out and "Not carried | scan" in r.out
    assert "which its JXL holds as stored but a decode may not give back" in r.out
    (j,) = r.jxls("scan")
    assert jxl_note(j, tmp_path) == notes_of(r.keep / "scan.tif")[0]
    assert [t for t in relation(j) if "leftout" in t] == [MARK]
    assert r.archive("--sync", "--delete-skipped") == 0
    assert (r.src / "scan.tif").exists() and "carries the mark" in r.out, r.out[-3000:]
    assert r.archive("--overwrite") == 0
    assert (r.src / "scan.tif").exists()
    assert [t for t in relation(j) if "leftout" in t] == [MARK]
    rc = r.decode("--exiftool-ignore-minor")
    if kind != "damaged" or make != "Canon":            # there ExifTool repairs it: no TIFF
        assert rc == 0 and not r.differences("scan"), r.dec_out[-3000:]


@needs_tools
@pytest.mark.parametrize("make", ["EPSON", "Canon"])
def test_the_other_notes_as_before(tmp_path, make):
    """Readable, SilverFast's, a text, cut at its end: the TIFF goes. The
    unreadable one past 60 KiB is left out, the TIFF kept."""
    files = {k: tiff([page(make, k)]) for k in ("canon", "nikon", "lsi1", "text", "cut")}
    files.update({f"high_{k}": tiff([page(make, k)], high=True) for k in ("blob", "damaged")})
    r = Round(tmp_path, files)
    assert r.archive() == 0, r.out[-3000:]
    assert sorted(p.stem for p in r.src.glob("*.tif")) == ["high_blob", "high_damaged"]
    for k in ("canon", "nikon", "lsi1", "text", "cut"):
        assert not [t for t in relation(r.jxls(k)[0]) if "leftout" in t], k
    for k in ("high_blob", "high_damaged"):
        assert [t for t in relation(r.jxls(k)[0]) if "leftout" in t] \
            and MARK not in relation(r.jxls(k)[0])


@needs_tools
def test_a_note_on_a_later_page_is_the_decoder_s(tmp_path):
    r = Round(tmp_path, {"scan": tiff([page("EPSON"), page("EPSON", "blob")], w=24, h=16)})
    assert r.archive() == 0 and not (r.src / "scan.tif").exists(), r.out[-3000:]
    assert r.decode() == 0 and "Not carried into the TIFF" in r.dec_out


RICOH = FIXTURES / "JPEG_varied" / "ricoh_caplio__R0010107.JPG"


@needs_tools
@pytest.mark.skipif(not RICOH.exists(), reason="the owner's photos")
def test_a_note_exiftool_repairs_decodes_where_the_docs_say(tmp_path):
    """known_issues.md: a real Ricoh note, written into a TIFF by ExifTool. The
    TIFF is deleted; its JXL decodes in a folder without a % in its path."""
    d = tmp_path / "旅 [v1]" / "a"
    t = write_tiff(d / "scan.tif", 1)
    r = subprocess.run(["exiftool", "-q", "-m", "-overwrite_original", "-charset",
                        "filename=utf8", "-tagsfromfile", str(RICOH), "-all:all", "-unsafe",
                        "-makernotes", "-@", "-"], input=f"{t}\n", text=True, encoding="utf-8",
                       capture_output=True)
    assert r.returncode == 0, r.stderr
    set_date(t, OLD)
    rc, out = run(tmp_path, "jxl_tiff_encoder", d, "--mode", "8", "--distance", "0.1", *DELETE,
                  *FAST)
    assert rc == 0 and not t.exists() and MARK not in relation(d / "scan.jxl"), out[-3000:]
    rc, out = run(tmp_path, "jxl_tiff_decoder", d, d / "back", "--mode", "2")
    assert rc == 0 and (d / "back" / "scan.tif").exists(), out[-3000:]


@needs_tools
@pytest.mark.skipif(not (FIXTURES / "TIFF_camera_thumb").exists(), reason="the owner's photos")
def test_real_camera_notes_are_not_called_unreadable(tmp_path):
    """The smallest real camera TIFFs with a maker note: deleted as before."""
    com = own("jxl_tiff_encoder")._common
    found = []
    for f in sorted((p for d in ("TIFF_camera_thumb", "TIFF16_varied") for p in
                     (FIXTURES / d).glob("*.tif")), key=lambda p: p.stat().st_size):
        try:
            n = com._exif_dirs(str(f))[1]["ExifIFD"].get(37500)
        except com._RawTiffError:
            continue
        if n is not None and not com._maker_note_plain(n):
            found.append(f)
    if not found:
        pytest.skip("no camera note in the fixtures")
    r = Round(tmp_path, {f.stem: f.read_bytes() for f in found[:3]})
    r.archive()
    assert "maker note ExifTool cannot read" not in r.out, r.out[-3000:]
