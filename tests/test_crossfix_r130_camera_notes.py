"""Round 130 (2.31.3-dev4), #1133: a TIFF whose first page has a camera's
maker note and whose later page has an EXIF of its own comes back. It was
archived and deleted, and no decode gave a TIFF."""
import json
import subprocess
import zipfile

import pytest

from _r129_helpers import (HOSTILE, REPO, Round, camera_note, needs_tools, notes_of, own, page,
                           relation, tags_of, tiff, tiff_differences)
from test_crossfix_r129_neighbours import _killed

MAKES = ("EPSON", "Canon", None)


def _reading(path, n=0):
    """What ExifTool reads of the maker note of page n (a TIFF) or a JXL."""
    r = subprocess.run(["exiftool", "-j", "-m", "-charset", "filename=utf8", "-MakerNotes:all",
                        "-@", "-"], input=f"{path}\n", text=True, encoding="utf-8",
                       capture_output=True)
    d = json.loads(r.stdout or "[{}]")[0]
    d.pop("SourceFile", None)
    return d


def _same_notes(name, keep, back):
    """Every page's note is the original's: its bytes, or for one that holds
    offsets from the file's start, moved with them; page 0's as ExifTool reads
    it (it may lay the note out anew)."""
    a, b = notes_of(keep), notes_of(back)[:len(notes_of(keep))]
    assert [n is None for n in a] == [n is None for n in b], (name, a, b)
    data = back.read_bytes()
    for p, (x, y) in enumerate(zip(a, b)):
        if x is None or x == y or y == camera_note(data.index(y), ">" if data[:2] == b"MM" else "<"):
            continue
        assert p == 0 and _reading(keep) == _reading(back) != {}, (name, p)


def _comes_back(tmp_path, files, *dec):
    r = Round(tmp_path, files)
    assert r.archive() == 0, r.out[-3000:]
    assert not list(r.src.glob("*.tif")), r.out[-3000:]
    assert r.decode(*dec) == 0, r.dec_out[-3000:]
    for name in files:
        assert not r.differences(name, notes=False), name
        _same_notes(name, r.keep / f"{name}.tif", r.back / f"{name}.tif")
        assert "jxlphoto-reduced:exif" not in relation(r.back / f"{name}.tif")
    return r


# ------------------------------------------------ #1133

ROWS = {
    "canon_then_an_exif": lambda m: [page(m, "canon"), page(m, exif=True)],
    "nikon_then_an_exif": lambda m: [page(m, "nikon"), page(m, exif=True)],
    "canon_then_a_thumbnail_with_an_exif": lambda m: [page(m, "canon"),
                                                      page(m, exif=True, thumb=True)],
    "canon_then_two_exifs": lambda m: [page(m, "canon"), page(m, exif=True),
                                       page(m, exif=True, full=True)],
    "nikon_then_canon": lambda m: [page(m, "nikon"), page(m, "canon")],
}


@needs_tools
@pytest.mark.parametrize("row", sorted(ROWS))
def test_a_camera_s_note_and_an_exif_on_a_later_page(tmp_path, row):
    """Every tag of every page back, without the flag."""
    files = {f"{m}_{'high' if h else 'low'}": tiff(ROWS[row](m), high=h)
             for m in MAKES for h in (False, True)
             # Under Canon ExifTool lays Canon's kind out anew: past 60 KiB
             # it is left out of the JXL, as ever, and the TIFF stays.
             # (On a later page it cannot lay it out at all.)
             if not (m == "Canon" and (h and row.startswith("canon") or row.endswith("canon")))}
    if row == "canon_then_an_exif":
        files["little"] = tiff([page("EPSON", "canon"), page("EPSON", exif=True)], bo="<",
                               high=True)
    _comes_back(tmp_path, files)


SAME = {
    "canon_on_both": lambda m: [page(m, "canon"), page(m, "canon")],
    "canon_then_silverfast": lambda m: [page(m, "canon"), page(m, "lsi1")],
    "silverfast_then_canon": lambda m: [page(m, "lsi1"), page(m, "canon")],
    "no_exif_on_page_1": lambda m: [page(m, "canon"), page()],
    "one_page": lambda m: [page(m, "canon")],
    "no_note_at_all": lambda m: [page(m, exif=True), page(m, exif=True)],
}


@needs_tools
@pytest.mark.parametrize("row", sorted(SAME))
def test_the_groups_that_came_back_already(tmp_path, row):
    r = _comes_back(tmp_path, {str(m): tiff(SAME[row](m), high=True) for m in ("EPSON", None)})
    if row == "no_exif_on_page_1":              # the mark that says so holds
        assert [bool(p["ExifIFD"]) for p in tags_of(r.back / "EPSON.tif")] == [True, False]


@needs_tools
def test_only_what_needs_it_is_written_again(tmp_path, monkeypatch):
    r = Round(tmp_path, {"one": tiff([page("EPSON", "canon")]),
                         "none": tiff([page("EPSON", exif=True), page("EPSON", exif=True)]),
                         "two": tiff([page("EPSON", "canon"), page("EPSON", exif=True)])})
    assert r.archive() == 0
    dec, seen = own("jxl_tiff_decoder"), {}
    real, wait = dec._common._tiff_patch_page, dec._wait_while_held
    late = []
    monkeypatch.setattr(dec, "_wait_while_held", lambda p: late.append(p) or wait(p))
    done = dec._patch_plain_notes

    def spy(path, plans):
        calls = []
        with monkeypatch.context() as m:
            m.setattr(dec._common, "_tiff_patch_page",
                      lambda p, n, *a, **k: calls.append(n) or real(p, n, *a, **k))
            out = done(path, plans)
        seen[name] = calls
        return out
    monkeypatch.setattr(dec, "_patch_plain_notes", spy)
    for name in ("one", "none", "two"):
        (entries,) = dec.collect_multipage_groups(r.jxls(name)).values()
        out = tmp_path / f"{name}.tif"
        assert dec.convert_multipage_jxl_group(entries[0][0], entries, out, out)[1] == "ok"
    assert seen == {"one": [], "none": [], "two": [1]} and len(late) == 1


@needs_tools
def test_the_masters_of_older_versions_come_back(tmp_path):
    """JXLs that v2.31.1 and v2.31.2 made of such TIFFs, whose TIFFs their own
    run deleted: a Canon's note and a Nikon's on page 0, an EXIF on page 1.
    v2.30.2's came back before, and do."""
    with zipfile.ZipFile(REPO / "tests" / "fixtures" / "r130_note_and_exif.zip") as z:
        z.extractall(tmp_path / HOSTILE)
    for old in ("v2.30.2", "v2.31.1", "v2.31.2"):
        r = Round.__new__(Round)
        r.tmp, r.jxl, r.keep = tmp_path, tmp_path / HOSTILE / old, tmp_path / HOSTILE / "keep"
        assert r.decode(to=f"back {old}") == 0, r.dec_out[-3000:]
        for name in ("canon", "nikon"):
            back = r.back / f"{name}.tif"
            if old == "v2.30.2":        # its JXLs hold page 0's note twice: as ever
                assert [len(n or b"") for n in notes_of(back)] == [
                    len(notes_of(r.keep / f"{name}.tif")[0])] * 2, name
                continue
            assert not tiff_differences(r.keep / f"{name}.tif", back, notes=False), (old, name)
            _same_notes(name, r.keep / f"{name}.tif", back)


@needs_tools
def test_a_decode_killed_before_the_later_page_is_set_right(tmp_path):
    r = Round(tmp_path, {"scan": tiff([page("EPSON", "canon"), page("EPSON", exif=True)])})
    assert r.archive() == 0
    back = tmp_path / HOSTILE / "back"
    for where in ("before_the_note", "note_half_written", "note_not_read_back"):
        _killed(tmp_path, "jxl_tiff_decoder", where, r.jxl, back, "--workers", "1")
        assert not (back / "scan.tif").exists() and len(r.jxls("scan")) == 2
    assert r.decode() == 0 and not r.differences("scan", notes=False)
