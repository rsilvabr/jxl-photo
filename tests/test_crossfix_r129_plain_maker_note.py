"""Round 129 (2.31.3-dev3), #1118 and #1119: a maker note whose format holds no
offset (SilverFast's "LSI1", a text one) is carried as bytes, by the encoder in
the EXIF block itself, by the decoder after ExifTool's last write -- whatever
Make the file names, whatever page the note is on and wherever it sat. Under a
camera's Make (what film-metadata-injector writes into a scan) ExifTool takes
such a note for that camera's directory and refuses every write.

The first half is the plan's table of what must be exact; the second the notes
that may hold offsets, whose answer must not change."""
import json
import struct
import subprocess
import sys
import zipfile

import numpy as np
import pytest
from PIL import Image

from _r129_helpers import (BLOB, FIXTURES, HOSTILE, LSI1, REPO, SCRIPTS, TEXT, Round, camera_note,
                           dated, env, exif_box, jxl_note, load, needs_tools, note_bytes,
                           notes_of, own, page, relation, run, tags_of, tiff, tiff_differences)

GOOD = (None, "EPSON", "Olympus")          # ExifTool gets to its LSI1 rule
BAD = ("Canon", "Nikon", "Minolta")        # it reads the note as a directory first
SAID = ("Maker note as stored", "Not carried", "Metadata left out", "WRITTEN UNCHECKED",
        "tag by tag", "COPY FAILED", "Traceback")


def _exact(tmp_path, files, enc=(), dec=(), record=False):
    """Archive the files with a delete and decode them: silent, exit 0, every
    TIFF deleted and back exactly. `record`: --encode-tag software, which
    adds its record to Software on purpose."""
    r = Round(tmp_path, files)
    assert r.archive(*enc) == 0, r.out[-3000:]
    assert not [w for w in SAID if w in r.out], r.out[-3000:]
    assert not list(r.src.glob("*.tif")), "a TIFF was kept"
    assert r.decode(*dec) == 0, r.dec_out[-3000:]
    assert not [w for w in SAID if w in r.dec_out], r.dec_out[-3000:]
    bad = {n: d for n in files if (d := [x for x in r.differences(n)
                                      if not (record and " IFD0 305: " in x)])}
    assert not bad, bad
    return r


# ------------------------------------------------ must be exact everywhere

EXACT = {
    "one_page_good_makes": {
        f"{m}_{h}": tiff([page(m, "lsi1")], high=h) for m in GOOD for h in (False, True)},
    "one_page_bad_makes_low": {m: tiff([page(m, "lsi1")]) for m in BAD},
    "one_page_bad_makes_high": {m: tiff([page(m, "lsi1")], high=True) for m in BAD},
    "pages_epson": {
        f"p{n}_{h}": tiff([page("EPSON", "lsi1"), page(thumb=True), page()][:n], high=h)
        for n in (2, 3) for h in (False, True)},
    "pages_canon_low": {
        f"p{n}": tiff([page("Canon", "lsi1"), page(thumb=True), page()][:n]) for n in (2, 3)},
    "pages_canon_high": {
        f"p{n}": tiff([page("Canon", "lsi1"), page(thumb=True), page()][:n], high=True)
        for n in (2, 3)},
    "a_later_page_epson": {
        "last": tiff([page("EPSON"), page(), page("EPSON", "lsi1")], high=True),
        "both": tiff([page("EPSON", "lsi1"), page("EPSON", "lsi1")], high=True),
        "exif0": tiff([page("EPSON", exif=True), page("EPSON", "lsi1")], high=True)},
    "a_later_page_canon": {
        "last": tiff([page("Canon"), page(), page("Canon", "lsi1")], high=True),
        "both": tiff([page("Canon", "lsi1"), page("Canon", "lsi1")]),
        "exif0": tiff([page("Canon", exif=True), page("Canon", "lsi1")], high=True)},
    # ExifTool's copy of page 0's note landed in the later page's EXIF too:
    # "MakerNotes 37500 added", no TIFF, under any Make (second opinion, 2.3).
    "a_later_page_with_an_exif_of_its_own": {
        f"{m}_{t}": tiff([page(m, "lsi1"), page(m, exif=True, thumb=t)], high=True)
        for m in (None, "EPSON", "Canon") for t in (False, True)},
    # Names a film photographer writes, on ExifTool's list too.
    "more_makes": {m.split()[0]: tiff([page(m, "lsi1")], high=True)
                   for m in ("SIGMA", "Asahi Pentax", "Leica Camera AG", "SONY", "Hasselblad")},
    "two_notes_that_differ": {
        "a": tiff([page("Canon", "lsi1"), page("Canon", "text")]),
        "b": tiff([page("Nikon", "text"), page("Nikon", "lsi1_cut")], high=True)},
    "little_endian": {
        f"{m}_{h}": tiff([page(m, "lsi1")], bo="<", high=h)
        for m in ("EPSON", "Canon") for h in (False, True)},
    "eight_bits": {m: tiff([page(m, "lsi1")], bits=8, high=True) for m in ("EPSON", "Canon")},
    # The Interop pointer sorts after every tag of the directory and must not
    # be written again as a tag (the planner's first version failed here).
    "gps_interop_orientation": {
        f"{m}_{bo == '<'}": tiff([page(m, "lsi1", full=True), page(m, "text", full=True)],
                                 bo=bo, high=True)
        for m in ("EPSON", "Canon") for bo in "<>"},
    "bigtiff": {
        f"{m}_{bo == '<'}_{h}": tiff([page(m, "lsi1", full=True), page()], big=True, bo=bo,
                                     high=h)
        for m in ("EPSON", "Canon") for bo in "<>" for h in (False, True)},
    "cut_and_long": {
        f"{k}_{m}": tiff([page(m, k)], high=True)
        for k in ("lsi1_cut", "lsi1_long") for m in ("EPSON", "Canon")},
    "text_note": {
        f"{m}_{h}": tiff([page(m, "text")], high=h)
        for m in ("EPSON", "Canon") for h in (False, True)},
    "text_note_on_page_2": {
        m: tiff([page(m), page(m, "text")], high=True) for m in ("EPSON", "Canon")},
    "text_note_padded_with_nuls": {
        m: tiff([page(m, TEXT + b"\0" * 27)], high=True) for m in ("EPSON", "Nikon")},
}


@needs_tools
@pytest.mark.parametrize("row", sorted(EXACT))
def test_exact(tmp_path, row):
    r = _exact(tmp_path, EXACT[row])
    for name, data in EXACT[row].items():
        assert sum(n is not None for n in notes_of(r.back / f"{name}.tif")) \
            == sum(n is not None for n in notes_of(r.keep / f"{name}.tif")), name


TWO = {"low": tiff([page("Canon", "lsi1"), page(thumb=True)]),
       "high": tiff([page("Nikon", "lsi1"), page()], high=True)}


@needs_tools
@pytest.mark.parametrize("args", [
    ("--multipage-mode", "split"), ("--multipage-mode", "split_all"),
    ("--encode-tag", "software"), ("--staging",)], ids=lambda a: a[-1].strip("-"))
def test_exact_with(tmp_path, args):
    if args == ("--staging",):
        args = ("--staging", tmp_path / "staging 旅 [1]")
    r = _exact(tmp_path, TWO, enc=args, record="software" in args)
    assert all(jxl_note(j, tmp_path) == LSI1 for n in TWO for j in r.jxls(n)[:1])


@needs_tools
def test_exact_without_a_word_when_lossy(tmp_path):
    """d=0.05: the picture is not the same, every tag is."""
    r = Round(tmp_path, TWO)
    rc, out = run(tmp_path, "jxl_tiff_encoder", r.src, r.jxl, "--distance", "0.05",
                  "--scan-distance", "0.05", "--delete-source", "--no-preflight",
                  "--delete-confirm-off", "--workers", "2")
    assert rc == 0 and not [w for w in SAID if w in out], out[-3000:]
    assert not list(r.src.glob("*.tif"))
    assert r.decode() == 0, r.dec_out[-3000:]
    assert not {n: d for n in TWO if (d := r.differences(n, pixels=False))}


@needs_tools
def test_ignore_keeps_the_tiff_for_its_pages(tmp_path):
    r = Round(tmp_path, TWO)
    r.archive("--multipage-mode", "ignore")
    assert len(list(r.src.glob("*.tif"))) == 2
    assert [jxl_note(j, tmp_path) for j in sorted(r.jxl.rglob("*.jxl"))] == [LSI1, LSI1]
    assert "Not carried" not in r.out and "Maker note as stored" not in r.out


@needs_tools
@pytest.mark.parametrize("args", [("--basic",), ("--none",), ("--depth", "8"),
                                  ("--exiftool-ignore-minor",),
                                  ("--none", "--exiftool-ignore-minor"),
                                  ("--no-reconstruct-multipage",)],
                         ids=lambda a: "_".join(a).strip("-"))
def test_the_note_is_there_after_a_decode_with(tmp_path, args):
    files = {**TWO, "one": tiff([page("Minolta", "lsi1", full=True)], high=True)}
    r = Round(tmp_path, files)
    assert r.archive() == 0, r.out[-3000:]
    assert r.decode(*args) == 0, r.dec_out[-3000:]
    assert not [w for w in SAID if w in r.dec_out], r.dec_out[-3000:]
    for t in sorted(r.back.rglob("*.tif")):
        assert notes_of(t)[0] == LSI1, t.name


@needs_tools
def test_without_a_delete_the_same_jxl(tmp_path):
    a, b = Round(tmp_path / "a", TWO), Round(tmp_path / "b", TWO)
    assert a.archive() == 0 and b.archive(delete=False) == 0
    assert len(list(b.src.glob("*.tif"))) == 2
    for x, y in zip(sorted(a.jxl.rglob("*.jxl")), sorted(b.jxl.rglob("*.jxl"))):
        assert exif_box(x) == exif_box(y) != []


@needs_tools
def test_the_decoded_tiff_archived_again_and_decoded_again(tmp_path):
    """The toolkit's own output fed back to it: nothing moves any more."""
    r = _exact(tmp_path, TWO)
    first = {n: (r.back / f"{n}.tif").read_bytes() for n in TWO}
    again = Round(tmp_path / "again", first)
    assert again.archive() == 0, again.out[-3000:]
    assert not list(again.src.glob("*.tif"))
    assert again.decode() == 0, again.dec_out[-3000:]
    assert not {n: d for n in TWO if (d := again.differences(n))}


# ------------------------------------------------ the decoder's second write

@needs_tools
@pytest.mark.parametrize("args", [(), ("--none",)], ids=["full", "none"])
def test_a_turned_codestream_keeps_the_reset_orientation(tmp_path, args):
    """The directories written again are read from the TIFF at that moment,
    not taken from the plan: a JXL whose codestream is turned (cjxl, from a
    JPEG whose EXIF says 6) has its Orientation and sizes reset by ExifTool
    first (#623)."""
    size = {40962: (4, struct.pack(">I", 96)), 40963: (4, struct.pack(">I", 64))}
    r = Round(tmp_path, {"one": tiff([page("Canon", "lsi1", full=True, exif_tags=size)])})
    assert r.archive() == 0
    (j,) = r.jxls("one")
    jpg = tmp_path / "turned.jpg"
    Image.fromarray(np.zeros((64, 96, 3), np.uint8) + 90).save(
        jpg, exif=b"Exif\0\0" + exif_box(j)[0][4:])
    j.unlink()
    p = subprocess.run(["cjxl", str(jpg), str(tmp_path / "t.jxl"), "-d", "1",
                        "--lossless_jpeg=0", "--compress_boxes=0"], capture_output=True)
    assert p.returncode == 0, p.stderr
    (tmp_path / "t.jxl").replace(j)
    assert r.decode(*args) == 0, r.dec_out[-3000:]
    p = tags_of(r.back / "one.tif")[0]
    assert p["ExifIFD"][37500][2] == LSI1
    assert int.from_bytes(p["IFD0"][274][2], "big") == 1
    assert [int.from_bytes(p["ExifIFD"][c][2], "big") for c in (40962, 40963)] == [64, 96]
    assert p["Interop"][1][2] == b"R98\0" and len(p["GPS"]) == 3


@needs_tools
@pytest.mark.parametrize("how", ["patch", "damage", "write"])
def test_a_note_that_did_not_arrive_is_the_file_s_error(tmp_path, monkeypatch, how):
    """The second write refused, its result damaged, or the disk full in the
    middle of it: an error, no TIFF, an existing TIFF untouched, the JXL
    kept."""
    r = Round(tmp_path, {"one": tiff([page("Canon", "lsi1")])})
    assert r.archive() == 0
    dec, j = own("jxl_tiff_decoder"), r.jxls("one")[0]
    out = tmp_path / "one.tif"
    out.write_bytes(b"what was there")
    monkeypatch.setattr(dec, "OVERWRITE", True)
    com = dec._common
    if how == "patch":
        def fail(*a, **k):
            raise com._RawTiffError("planted")
        real = com._tiff_patch_page
        monkeypatch.setattr(com, "_tiff_patch_page", lambda *a, **k: (
            fail() if k.get("maker_note") else real(*a, **k)))
    elif how == "damage":
        real = dec._patch_plain_notes

        def damaged(path, plans):
            assert real(path, plans) is None
            data = path.read_bytes()
            at = data.rindex(LSI1)
            path.write_bytes(data[:at + 60] + b"\xee" + data[at + 61:])
        monkeypatch.setattr(dec, "_patch_plain_notes", damaged)
    else:
        import builtins
        import errno
        real_open = builtins.open
        armed = []

        class Full:
            def __init__(self, f):
                self.f = f

            def __enter__(self):
                return self

            def __exit__(self, *a):
                self.f.close()

            def __getattr__(self, name):
                return getattr(self.f, name)

            def write(self, data):
                self.f.write(data[:50])
                self.f.flush()
                raise OSError(errno.ENOSPC, "No space left on device")

        def opened(path, mode="r", *a, **k):
            f = real_open(path, mode, *a, **k)
            if mode == "r+b" and armed and armed.pop():
                return Full(f)
            return f
        real = dec._patch_plain_notes

        def armed_patch(path, plans):
            before = path.read_bytes()
            armed.append(True)
            why = real(path, plans)
            assert why and path.read_bytes() == before      # undone to the byte
            return why
        monkeypatch.setattr(dec, "_patch_plain_notes", armed_patch)
        monkeypatch.setattr(com, "open", opened, raising=False)
    tmp = tmp_path / ("0" * 32 + "_one.tif.tmp")
    got = dec.convert_multipage_jxl_group(j, [(j, 0, False, False, 0, False, 16)], tmp, out)
    assert got[1] == "error", got
    assert out.read_bytes() == b"what was there" and j.exists() and not tmp.exists()


# ------------------------------------------------ the gate

@needs_tools
@pytest.mark.parametrize("make", ["EPSON", "Canon"])
@pytest.mark.parametrize("change", ["a_byte", "zeroed"])
def test_a_changed_note_in_the_jxl_keeps_the_tiff(tmp_path, make, change):
    r = Round(tmp_path, {"one": tiff([page(make, "lsi1")])})
    assert r.archive(delete=False) == 0
    j = r.jxls("one")[0]
    b = j.read_bytes()
    assert b.count(LSI1) == 1
    bad = (b"\0" * 130 if change == "zeroed"
           else LSI1[:60] + bytes([LSI1[60] ^ 1]) + LSI1[61:])
    j.write_bytes(b.replace(LSI1, bad))
    dated(j, 60)
    r.archive("--sync", "--delete-skipped")
    assert (r.src / "one.tif").exists(), r.out[-3000:]
    assert "a note of plain bytes" in r.out or change == "zeroed", r.out[-3000:]


@needs_tools
def test_a_jxl_of_v2312_comes_back_without_the_flag(tmp_path):
    """v2.31.2 put the note of a one-page scan below 60 KiB into the block at
    its own offset (zeros before it): the JXL is whole and only its decode
    failed. The Exif box is built here as it did."""
    data = tiff([page("Canon", "lsi1")])
    r = Round(tmp_path, {"one": data})
    assert r.archive() == 0
    j = r.jxls("one")[0]
    com = load("jxl_photo_common")
    _bo, d = com._exif_dirs(str(r.keep / "one.tif"), 0)
    at = d["ExifIFD"][37500].offset
    assert at < 200
    own = exif_box(j)[0][4:]
    ifd = {c: t for c, t in com._exif_blob_dirs(own)[1]["ExifIFD"].items()}
    ifd0 = {c: t for c, t in com._exif_blob_dirs(own)[1]["IFD0"].items() if c != 34665}
    buf = bytearray(b"MM\0*" + b"\0" * (at - 4) + LSI1)

    def directory(tags, last=()):
        entries, data_at = b"", len(buf) + 2 + 12 * (len(tags) + len(last)) + 4
        values = b""
        for code in sorted(tags):
            t = tags[code]
            v = bytes(t.value)
            if code == 37500:
                f = struct.pack(">I", at)
            elif len(v) > 4:
                f = struct.pack(">I", data_at + len(values))
                values += v + b"\0" * (len(v) % 2)
            else:
                f = v.ljust(4, b"\0")
            entries += struct.pack(">HHI", code, t.type, t.count) + f
        where = len(buf)
        for code, value in last:
            entries += struct.pack(">HHII", code, 4, 1, value)
        buf.extend(struct.pack(">H", len(tags) + len(last)) + entries + b"\0" * 4 + values)
        return where
    exif_at = directory(ifd)
    buf[4:8] = struct.pack(">I", directory(ifd0, [(34665, exif_at)]))
    payload = b"\0\0\0\0" + bytes(buf)
    old = exif_box(j)[0]
    b = j.read_bytes()
    j.write_bytes(b.replace(struct.pack(">I", len(old) + 8) + b"Exif" + old,
                            struct.pack(">I", len(payload) + 8) + b"Exif" + payload))
    assert jxl_note(j, tmp_path) == LSI1
    assert r.decode() == 0, r.dec_out[-3000:]
    assert not r.differences("one")


@needs_tools
def test_an_old_group_whose_pages_all_hold_page_0_s_note(tmp_path):
    """v2.30.2 gave every page's JXL page 0's EXIF, the note included, without
    the jxlphoto-exif:inherited mark (its own three JXLs of a 3-page scan, in
    tests/fixtures). v2.31.2 said "Not carried" and marked the TIFF a reduced
    copy, which its encoder then refused to archive again; every page has the
    note all the same."""
    r = Round(tmp_path, {})
    r.jxl.mkdir()
    with zipfile.ZipFile(REPO / "tests/fixtures/r129_v2302_three_pages.zip") as z:
        z.extractall(r.jxl)
    js = r.jxls("scan")
    assert [jxl_note(j, tmp_path) for j in js] == [LSI1] * 3
    assert not [t for j in js for t in relation(j) if "exif:inherited" in t]
    assert r.decode() == 0, r.dec_out[-3000:]
    assert not [w for w in SAID if w in r.dec_out], r.dec_out[-3000:]
    t = r.back / "scan.tif"
    assert notes_of(t) == [LSI1] * 3
    assert not [x for x in relation(t) if "jxlphoto-reduced" in x]


@needs_tools
def test_a_group_with_the_inherited_mark_gets_no_exif_on_its_later_pages(tmp_path):
    r = _exact(tmp_path, {"scan": tiff([page("Canon", "lsi1"), page(thumb=True), page()])})
    js = r.jxls("scan")
    assert ["jxlphoto-exif:inherited" in relation(j) for j in js] == [False, True, True]
    assert [jxl_note(j, tmp_path) for j in js] == [LSI1] * 3
    assert [bool(p["ExifIFD"]) for p in tags_of(r.back / "scan.tif")] == [True, False, False]


# ------------------------------------------------ the rule alone

def test_which_notes_are_plain():
    com = load("jxl_photo_common")

    def plain(value, typ=7):
        return com._maker_note_plain(com._RawTag(typ, len(value), value, 1000, len(value)))
    for v in (LSI1, LSI1[:61], LSI1[:5], note_bytes("lsi1_long", 0, ">"), TEXT, TEXT + b"\0\0",
              b"line 1\r\nline 2\t\n"):
        assert plain(v), v[:30]
        assert com._maker_note_self_relative(v)
        assert com._maker_note_layout(v, ">", 1000) == ([], [])
        assert com._maker_note_moved(v, ">", 1000, 7) == v
    for v in (b"", b"\0" * 12, BLOB, TEXT[:9] + b"\x01" + TEXT[9:], TEXT + b"\0x",
              TEXT + "é".encode(), b"LSI2\0" + LSI1[5:], b"\0" + LSI1,
              note_bytes("nikon", 0, ">"), b"OLYMPUS\0II\x03\0" + camera_note(12, "<"),
              b"FUJIFILM\x0c\0\0\0" + camera_note(12, "<"), camera_note(500, ">"),
              camera_note(500, "<"), note_bytes("damaged", 8, ">")):
        assert not plain(v), v[:30]
    assert not plain(LSI1, typ=3) and not plain(LSI1, typ=4)
    assert not com._maker_note_plain(None)
    assert not com._maker_note_plain(com._RawTag(7, 1 << 27, None, 1000, 1 << 27))


# ------------------------------------------------ notes that may hold offsets

@needs_tools
@pytest.mark.parametrize("make", ["EPSON", "Canon"])
def test_no_note_and_readable_notes_as_before(tmp_path, make):
    """No note; Nikon's, with its own header, low and high, on page 1 and 2;
    Canon's kind where ExifTool moves it with its offsets."""
    files = {"none": tiff([page(make, exif=True, full=True), page()], high=True),
             "nikon_low": tiff([page(make, "nikon")]),
             "nikon_high": tiff([page(make, "nikon")], high=True),
             "nikon_p2": tiff([page(make), page(make, "nikon")], high=True)}
    if make == "EPSON":
        files.update(canon_low=tiff([page(make, "canon")]),
                     canon_high=tiff([page(make, "canon")], high=True),
                     canon_p2=tiff([page(make), page(make, "canon")], high=True))
    r = Round(tmp_path, files)
    assert r.archive() == 0, r.out[-3000:]
    assert not list(r.src.glob("*.tif")), r.out[-3000:]
    assert r.decode() == 0, r.dec_out[-3000:]
    for name in files:
        assert not r.differences(name, notes=name.startswith(("none", "nikon"))), name
    for name in (n for n in files if n.startswith("canon")):
        (got,) = [n for n in notes_of(r.back / f"{name}.tif") if n is not None]
        at = (r.back / f"{name}.tif").read_bytes().index(got)
        assert got == camera_note(at, ">"), name        # moved with its offsets


@needs_tools
def test_a_canon_note_under_canon_as_before(tmp_path):
    """ExifTool rebuilds this one with another size: at its own offset below
    60 KiB, left out above it."""
    r = Round(tmp_path, {"low": tiff([page("Canon", "canon")]),
                         "high": tiff([page("Canon", "canon")], high=True)})
    r.archive()
    assert [p.stem for p in r.src.glob("*.tif")] == ["high"]
    assert "Maker note as stored | low" in r.out and "Not carried | high" in r.out, r.out
    assert jxl_note(r.jxls("high")[0], tmp_path) is None


@needs_tools
@pytest.mark.parametrize("make", ["EPSON", "Canon"])
@pytest.mark.parametrize("kind", ["blob", "damaged"])
def test_a_note_nobody_can_read_as_before(tmp_path, make, kind):
    """Another program's binary note, a damaged directory: at its own offset
    (one warning) and a decode that asks for the flag, or left out. The TIFF is
    kept either way (round 130, #1134; until then only where it is left out)."""
    r = Round(tmp_path, {"low": tiff([page(make, kind)]),
                         "high": tiff([page(make, kind)], high=True)})
    r.archive()
    assert sorted(p.stem for p in r.src.glob("*.tif")) == ["high", "low"]
    assert "Maker note as stored | low" in r.out and "Not carried | high" in r.out, r.out
    low = r.jxls("low")[0]
    assert jxl_note(low, tmp_path) == [n for n in notes_of(r.keep / "low.tif")][0]
    assert jxl_note(r.jxls("high")[0], tmp_path) is None
    assert r.decode() == 1
    assert not (r.back / "low.tif").exists() and low.exists()
    assert "--exiftool-ignore-minor" in r.dec_out


@needs_tools
def test_a_note_cut_at_its_end_as_before(tmp_path):
    """Its last value ends outside it: below 60 KiB byte for byte at its own
    offset, above it left out and the TIFF kept."""
    files = {f"{m}_{h}": tiff([page(m, "cut")], high=h)
             for m in ("EPSON", "Canon") for h in (False, True)}
    r = Round(tmp_path, files)
    assert r.archive() == 0, r.out[-3000:]
    assert sorted(p.stem for p in r.src.glob("*.tif")) == ["Canon_True", "EPSON_True"], r.out
    for m in ("EPSON", "Canon"):
        assert jxl_note(r.jxls(f"{m}_False")[0], tmp_path) \
            == notes_of(r.keep / f"{m}_False.tif")[0]
        assert f"Maker note as stored | {m}_False" in r.out


@needs_tools
@pytest.mark.parametrize("make", ["EPSON", "Canon"])
def test_two_notes_in_one_directory_keep_the_tiff(tmp_path, make):
    r = Round(tmp_path, {"two": tiff([page(make, "lsi1", dup="lsi1")], high=True)})
    r.archive()
    assert (r.src / "two.tif").exists(), r.out[-3000:]


@needs_tools
def test_a_text_note_over_the_block_s_limit_for_one_tag(tmp_path):
    """1.2 MB of text: past what the block takes for one tag it goes by
    ExifTool, as before, and is exact where ExifTool lets it."""
    long = (TEXT + b"\n") * 32000
    r = Round(tmp_path, {"long": tiff([page("EPSON", long)], high=True)})
    r.archive()
    if not (r.src / "long.tif").exists():
        assert r.decode() == 0, r.dec_out[-3000:]
        assert not r.differences("long")


# ------------------------------------------------ the owner's scans

SCANS = {"konica": "TIFF_scans_varied/rgb8_adobergb_silverfast__konica400-4.tif",
         "sfproft": "TIFF_scans_varied/rgb16_sfproft_linear__0005.tif",
         "lomo": "TIFF_scans_varied/rgb8_84mp__lomo400.tif"}


@needs_tools
@pytest.mark.parametrize("scan", sorted(SCANS))
def test_a_real_scan_with_a_camera_s_make(tmp_path, scan):
    """What film-metadata-injector makes of a SilverFast scan: Make and Model
    set in the raw TIFF, the note as it was."""
    src = FIXTURES / SCANS[scan]
    if not src.exists():
        pytest.skip("the owner's files are not here")
    r = Round(tmp_path, {})
    com = load("jxl_photo_common")
    for d in (r.src, r.keep):
        (d / "scan.tif").write_bytes(src.read_bytes())
        com._tiff_patch_page(str(d / "scan.tif"), 0,
                             set_tags={271: (2, 6, b"Canon\0"), 272: (2, 5, b"AE-1\0")})
    assert notes_of(r.keep / "scan.tif")[0].startswith(b"LSI1\0")
    assert r.archive() == 0, r.out[-3000:]
    assert not (r.src / "scan.tif").exists(), r.out[-3000:]
    assert r.decode() == 0, r.dec_out[-3000:]
    assert not r.differences("scan")


# ------------------------------------------------ photo-backup's way: --serve

@needs_tools
def test_a_serve_process_gives_what_single_calls_give(tmp_path):
    """The encoder and the decoder kept open, as photo-backup runs them: the
    plain notes, a note left out of the JXL and one left out of the TIFF, each
    job's answer its own -- nothing said in one job is left for the next."""
    files = {"plain": tiff([page("Canon", "lsi1"), page(thumb=True)], high=True),
             "left_out": tiff([page("Canon", "blob")], high=True),
             "later_page": tiff([page("Canon"), page("Canon", "blob")], w=24, h=16),
             "text": tiff([page("Nikon"), page("Nikon", "text")])}
    r = Round(tmp_path, files)
    order = ["plain", "left_out", "later_page", "text", "plain", "later_page"]

    def serve(script, options, jobs):
        for _in, out in jobs:
            out.mkdir(parents=True)
        p = subprocess.run(
            [sys.executable, str(SCRIPTS / f"{script}.py"), "--serve", *options],
            input="".join(json.dumps({"id": str(i), "input": str(a), "output": str(b)}) + "\n"
                          for i, (a, b) in enumerate(jobs)).encode("ascii"),
            capture_output=True, timeout=600, env=env(tmp_path))
        out = [json.loads(x) for x in p.stdout.decode("ascii").splitlines() if x.strip()]
        assert out[0]["serve"] == 1
        return out[1:len(jobs) + 1]
    jxl, back = tmp_path / HOSTILE / "s_jxl", tmp_path / HOSTILE / "s_back"
    got = serve("jxl_tiff_encoder", ("--mode", "0", "--distance", "0", "--effort", "1",
                                     "--workers", "1"),
                [(r.src / f"{n}.tif", jxl / f"{i}_{n}") for i, n in enumerate(order)])
    assert [a["exit"] for a in got] == [0] * 6, got
    assert [bool(a["not_perfect"]) for a in got] == [n == "left_out" for n in order]
    for i, n in enumerate(order):
        marks = [t for j in sorted((jxl / f"{i}_{n}").glob("*.jxl")) for t in relation(j)
                 if "leftout" in t]
        assert len(marks) == (n == "left_out"), (n, marks)
    got = serve("jxl_tiff_decoder", ("--mode", "0", "--workers", "1", "--depth-policy",
                                     "preserve_original", "--no-preview"),
                [(jxl / f"{i}_{n}", back / f"{i}_{n}") for i, n in enumerate(order)])
    assert [a["exit"] for a in got] == [0] * 6, got
    assert [bool(a["not_perfect"]) for a in got] == [n == "later_page" for n in order]
    for i, n in enumerate(order):
        (t,) = (back / f"{i}_{n}").glob("*.tif")
        diffs = tiff_differences(r.keep / f"{n}.tif", t)
        assert bool(diffs) == (n in ("left_out", "later_page")), (n, diffs)
        assert all(" 37500: " in d for d in diffs), diffs
