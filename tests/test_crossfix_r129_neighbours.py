"""Round 129 (2.31.3-dev3), the three neighbours of the maker note's fix:
#1120, what a decode says it leaves out never stops it; #1121, a maker note
left out of a JXL is marked in it; #1122, a restamp (and the adopt stamp)
leaves the EXIF of a master with a maker note byte for byte as it is."""
import os
import shutil
import struct
import subprocess
import sys
import time

import pytest

from _r129_helpers import (ENC, HOSTILE, LSI1, SCRIPTS, Round, env, exif_box, jxl_note, load,
                           needs_tools, notes_of, own, page, relation, tag, tiff)

LEFT = "jxlphoto-leftout:metadata:a-camera-maker-note"


def boxes(path):
    """[(type, whole box)] of a JXL."""
    return boxes_in(path.read_bytes())


def boxes_in(b):
    i, out = 0, []
    while i < len(b):
        size = struct.unpack(">I", b[i:i + 4])[0]
        if size == 1:
            size = struct.unpack(">Q", b[i + 8:i + 16])[0]
        size = size or len(b) - i
        out.append((b[i + 4:i + 8], b[i:i + size]))
        i += size
    return out


# ------------------------------------------------ #1120

@needs_tools
@pytest.mark.parametrize("make", ["EPSON", "Canon"])
@pytest.mark.parametrize("kind", ["blob", "damaged"])
def test_a_note_the_decoder_leaves_out_on_a_later_page(tmp_path, make, kind):
    """Its TIFF is gone: until now nothing brought it back, flag or not. The
    TIFF is made, without that note and marked; the JXLs stay, also in the
    next run."""
    r = Round(tmp_path, {"scan": tiff([page(make), page(make, kind)], w=24, h=16)})
    assert r.archive() == 0 and not (r.src / "scan.tif").exists(), r.out[-3000:]
    assert r.decode("--delete-source", "--delete-confirm-off") == 0, r.dec_out[-3000:]
    assert "Not carried into the TIFF" in r.dec_out
    assert "Metadata left out" in r.dec_out
    assert len(r.jxls("scan")) == 2
    diffs = r.differences("scan")
    assert len(diffs) == 1 and "page 1 ExifIFD 37500" in diffs[0], diffs
    assert "jxlphoto-reduced:exif" in relation(r.back / "scan.tif")
    r.decode("--sync", "--delete-source", "--delete-skipped", "--delete-confirm-off")
    assert len(r.jxls("scan")) == 2, r.dec_out[-3000:]


@needs_tools
def test_the_same_loss_on_a_page_the_decoder_did_not_name(tmp_path, monkeypatch):
    """Two pages lose the note, the decoder names one: unexpected, the
    group's error."""
    r = Round(tmp_path, {"scan": tiff([page("Canon"), page("Canon", "blob"),
                                       page("Canon", "blob")], w=24, h=16)})
    assert r.archive() == 0, r.out[-3000:]
    dec = own("jxl_tiff_decoder")
    real = dec._page_patch_plan
    silent = []

    def plan(jxl, block, page_no, *a):
        p = real(jxl, block, page_no, *a)
        if page_no in silent:
            p["left_out"].clear()
        return p
    monkeypatch.setattr(dec, "_page_patch_plan", plan)
    (entries,) = dec.collect_multipage_groups(r.jxls("scan")).values()
    out = tmp_path / "out.tif"
    got = dec.convert_multipage_jxl_group(entries[0][0], entries, out, out)
    assert got[1] == "ok", got
    assert len(dec._unarchived_content_keys) == 1
    out.unlink()
    silent.append(2)
    (entries,) = dec.collect_multipage_groups(r.jxls("scan")).values()
    assert not dec._unarchived_content_keys, "run state left from the run before"
    got = dec.convert_multipage_jxl_group(entries[0][0], entries, out, out)
    assert got[1] == "error" and "page 2: MakerNotes 37500 lost" in got[2], got
    assert not out.exists()


@needs_tools
def test_a_pointer_s_code_inside_the_exif_directory(tmp_path):
    """A phone's 514 in its ExifIFD (round 119's N-9) points into the old
    file: named, left out, and the decode goes on -- on page 0 and on a later
    page."""
    more = {514: (4, struct.pack(">I", 4711))}
    r = Round(tmp_path, {"one": tiff([page("Canon", exif=True, exif_tags=more)]),
                         "two": tiff([page("Canon", exif=True),
                                      page("Canon", exif=True, exif_tags=more)])})
    r.archive()
    if not r.jxls("one") or not r.jxls("two"):
        pytest.fail(r.out[-3000:])
    assert r.decode() == 0, r.dec_out[-3000:]
    for name, n in (("one", 0), ("two", 1)):
        diffs = r.differences(name)
        assert len(diffs) == 1 and f"page {n} ExifIFD 514" in diffs[0], diffs


# ------------------------------------------------ #1121

@needs_tools
@pytest.mark.parametrize("make", ["EPSON", "Canon"])
def test_a_note_left_out_is_marked_once_in_its_jxl(tmp_path, make):
    files = {"one": tiff([page(make, "blob")], high=True),
             "later": tiff([page(make), page(make, "blob")], high=True),
             "both": tiff([page(make, "blob"), page(make, "damaged")], high=True)}
    r = Round(tmp_path, files)
    for again in ((), ("--overwrite",)):
        r.archive(*again)
        assert len(list(r.src.glob("*.tif"))) == 3, r.out[-3000:]
        for name, pages in (("one", (0,)), ("later", (1,)), ("both", (0, 1))):
            js = r.jxls(name)
            for i in pages:
                marks = [t for t in relation(js[i]) if t.startswith("jxlphoto-leftout:")]
                assert len(marks) == 1 and marks[0].startswith(LEFT), (name, i, marks)
        for j in r.jxl.rglob("*.jxl"):
            assert jxl_note(j, tmp_path) is None
            types = [t for t, _b in boxes(j)]
            assert types.count(b"Exif") == types.count(b"xml ") == 1, types
            assert types.index(b"Exif") < types.index(b"xml ") < min(
                types.index(t) for t in (b"jxlc", b"jxlp") if t in types), types
    # Everything else of the EXIF is as in the TIFF.
    assert r.decode() == 0, r.dec_out[-3000:]
    for name in files:
        assert all(" 37500: " in d for d in r.differences(name)), r.differences(name)


@needs_tools
def test_no_mark_without_a_loss(tmp_path):
    r = Round(tmp_path, {"plain": tiff([page("Canon", "lsi1")], high=True),
                         "low": tiff([page("Canon", "cut")])})
    assert r.archive() == 0
    for j in r.jxl.rglob("*.jxl"):
        assert not [t for t in relation(j) if "leftout" in t], j.name


# ------------------------------------------------ #1122

KINDS = {"lsi1_canon": page("Canon", "lsi1"), "lsi1_epson": page("EPSON", "lsi1"),
         "text_nikon": page("Nikon", "text"), "blob_canon": page("Canon", "blob"),
         "damaged_canon": page("Canon", "damaged"), "nikon": page("Nikon", "nikon"),
         "canon_epson": page("EPSON", "canon", full=True)}


def _renamed(r):
    """The source folder under another name: what --restamp-moved mends."""
    new = r.src.with_name("in 改名 [2]")
    r.src.rename(new)
    r.src = new


@needs_tools
def test_a_restamp_leaves_the_exif_as_it_is(tmp_path):
    files = {k: tiff([p]) for k, p in KINDS.items()}
    files["none"] = tiff([page("Canon", exif=True)])
    r = Round(tmp_path, files)
    assert r.archive(delete=False) == 0, r.out[-3000:]
    before = {n: (exif_box(r.jxls(n)[0]), boxes(r.jxls(n)[0]), relation(r.jxls(n)[0]),
                  r.jxls(n)[0].stat().st_mtime_ns) for n in files}
    _renamed(r)
    assert r.archive("--restamp-moved", delete=False) == 0, r.out[-3000:]
    assert "RESTAMP FAILED" not in r.out
    for n in files:
        j, (exif, bxs, rel, mtime) = r.jxls(n)[0], before[n]
        assert exif_box(j) == exif and len(exif) == 1, n
        assert [b for b in boxes(j) if b[0] != b"xml "] == [b for b in bxs if b[0] != b"xml "], n
        assert j.stat().st_mtime_ns == mtime
        now = relation(j)
        src = [t for t in now if t.startswith("jxlphoto-src:")]
        assert len(src) == 1 and src[0] not in rel
        was = [t for t in now if t.startswith("jxlphoto-was:")]     # the bytes it had (3.0.0-beta2)
        assert len(was) == 1
        assert sorted(t for t in now if t not in (src[0], was[0])) == sorted(
            t for t in rel if not t.startswith("jxlphoto-src:")), n
    # The run after it knows them all; the two whose note ExifTool cannot read
    # keep their TIFF (round 130, #1134).
    assert r.archive("--sync", "--delete-skipped") == 0, r.out[-3000:]
    assert sorted(p.stem for p in r.src.glob("*.tif")) == ["blob_canon", "damaged_canon"], \
        r.out[-3000:]


@needs_tools
def test_a_restamp_with_a_brob_exif_a_tag_box_and_a_thumbnail(tmp_path):
    """The Exif box compressed (brob), the toolkit's tag box and an Explorer
    thumbnail: every box but the XMP's stays byte for byte."""
    imagecodecs = pytest.importorskip("imagecodecs")
    if not hasattr(imagecodecs, "brotli_encode"):
        pytest.skip("imagecodecs without brotli")
    r = Round(tmp_path, {})
    data = tiff([page("Canon", "lsi1")])
    (r.src / "a.tif").write_bytes(data)
    com = load("jxl_photo_common")
    com._tiff_patch_page(str(r.src / "a.tif"), 0,
                         set_tags={51169: (7, 90000, bytes(range(250)) * 360)})
    assert r.archive("--explorer-thumbnail", "on", delete=False) == 0, r.out[-3000:]
    (j,) = r.jxls("a")
    parts = boxes(j)
    out = b""
    for typ, whole in parts:
        if typ == b"Exif":
            p = b"Exif" + bytes(imagecodecs.brotli_encode(whole[8:]))
            whole = struct.pack(">I", len(p) + 8) + b"brob" + p
        out += whole
    j.write_bytes(out)
    try:
        com._exif_blob_of(own("jxl_tiff_encoder")._G, str(j), "jxl")
    except com._RawTiffError:
        pytest.skip("this ExifTool reads no brob box")
    before = boxes(j)
    assert {b"brob", b"uuid"} <= {t for t, _b in before} or len(before) > 6, [
        t for t, _b in before]
    _renamed(r)
    assert r.archive("--restamp-moved", delete=False) == 0, r.out[-3000:]
    assert [b for b in boxes(j) if b[0] != b"xml "] == [b for b in before if b[0] != b"xml "]


@needs_tools
@pytest.mark.parametrize("kind", ["none", "lsi1"])
def test_an_exif_a_restamp_changed_is_never_put_in_place(tmp_path, monkeypatch, kind):
    """Both ways of the restamp compare the Exif box: also where ExifTool edits
    the file with the EXIF in it (a master without a maker note)."""
    p = page("Canon", exif=True) if kind == "none" else page("Canon", "lsi1")
    r = Round(tmp_path, {"a": tiff([p])})
    assert r.archive(delete=False) == 0
    enc, (j,) = own("jxl_tiff_encoder"), r.jxls("a")
    before, com = j.read_bytes(), enc._common
    real = com._ordered_box_parts

    def damaged(boxes):
        out = []
        for typ, header, payload in real(boxes):
            q = bytes(payload)
            out.append((typ, header, q[:-1] + bytes([q[-1] ^ 1]) if typ == b"Exif" else q))
        return out
    monkeypatch.setattr(com, "_ordered_box_parts", damaged)
    old = [t for t in relation(j) if t.startswith("jxlphoto-src:")][0]
    args = [f"-XMP-dc:Relation-={old}", "-XMP-dc:Relation+=jxlphoto-src:new"]
    assert enc._rewrite_master_relation(j, args, "new") == "the EXIF did not come back as it was"
    assert j.read_bytes() == before and [x.name for x in j.parent.iterdir()] == [j.name]
    monkeypatch.undo()
    assert enc._rewrite_master_relation(j, args, "new") is None
    assert exif_box(j) == [b[8:] for t, b in boxes_in(before) if t == b"Exif"]


@needs_tools
def test_a_restamp_of_a_master_without_an_exif_box(tmp_path):
    """Nothing before, nothing after: equal. A bare codestream holds none."""
    r = Round(tmp_path, {"a": tiff([page("Canon", exif=True)])})
    assert r.archive(delete=False) == 0
    enc, (j,) = own("jxl_tiff_encoder"), r.jxls("a")
    com = enc._common
    com._drop_exif_boxes(j)
    old = [t for t in relation(j) if t.startswith("jxlphoto-src:")][0]
    assert enc._rewrite_master_relation(
        j, [f"-XMP-dc:Relation-={old}", "-XMP-dc:Relation+=jxlphoto-src:new"], "new") is None
    assert not exif_box(j) and "jxlphoto-src:new" in relation(j)
    assert com._exif_boxes_of(j) == []
    bare = tmp_path / "bare.jxl"
    bare.write_bytes(b"\xff\x0a" + b"x" * 50)
    assert com._exif_boxes_of(bare) == []


@needs_tools
@pytest.mark.parametrize("how", ["raises", "other_bytes"])
def test_a_put_back_that_fails_leaves_the_master(tmp_path, monkeypatch, how):
    r = Round(tmp_path, {"a": tiff([page("Canon", "lsi1")])})
    assert r.archive(delete=False) == 0
    enc, (j,) = own("jxl_tiff_encoder"), r.jxls("a")
    com, before = enc._common, j.read_bytes()
    real = com._put_boxes_back

    def bad(path, taken):
        if how == "raises":
            raise OSError("planted")
        typ, header, payload = taken[0]
        p = bytes(payload)
        real(path, [(typ, header, p[:-1] + bytes([p[-1] ^ 1]))])
    monkeypatch.setattr(com, "_put_boxes_back", bad)
    old = [t for t in relation(j) if t.startswith("jxlphoto-src:")][0]
    why = enc._rewrite_master_relation(
        j, [f"-XMP-dc:Relation-={old}", "-XMP-dc:Relation+=jxlphoto-src:new"], "new")
    assert why and ("planted" in why or "did not come back" in why), why
    assert j.read_bytes() == before
    assert [p.name for p in j.parent.iterdir()] == [j.name]


@needs_tools
def test_the_adopt_stamp_too(tmp_path):
    """A master without provenance marks (an old one) whose EXIF holds the
    note: --provenance adopt compares the pixels and writes the marks, the
    EXIF stays."""
    r = Round(tmp_path, {"a": tiff([page("Canon", "lsi1")], high=True)})
    assert r.archive(delete=False) == 0
    com, (j,) = load("jxl_photo_common"), r.jxls("a")
    exif = exif_box(j)
    work = tmp_path / "work.jxl"
    shutil.copyfile(j, work)
    taken = com._drop_exif_boxes(work)
    gone = [t for t in relation(work) if t.startswith(("jxlphoto-src:", "jxlphoto-srcsum:"))]
    assert len(gone) == 2
    tag(work, *[f"-XMP-dc:Relation-={t}" for t in gone])
    com._put_boxes_back(work, taken)
    shutil.copyfile(work, j)
    os.utime(j, (time.time() + 60,) * 2)
    r.archive("--sync", "--provenance", "adopt", "--delete-skipped")
    assert "stamped 1 of 1" in r.out, r.out[-3000:]
    assert exif_box(j) == exif
    assert [t for t in relation(j) if t.startswith("jxlphoto-src:")] == [
        t for t in gone if t.startswith("jxlphoto-src:")]
    assert not (r.src / "a.tif").exists(), r.out[-3000:]
    assert r.decode() == 0 and notes_of(r.back / "a.tif")[0] == LSI1


@needs_tools
def test_the_boxes_go_back_as_they_were(tmp_path):
    """Out and back in: the file is the same to the byte; a JXL without an
    Exif box gives nothing back."""
    r = Round(tmp_path, {"a": tiff([page("Canon", "lsi1")])})
    assert r.archive(delete=False) == 0
    com, (j,) = load("jxl_photo_common"), r.jxls("a")
    before = j.read_bytes()
    taken = com._drop_exif_boxes(j)
    assert [t[0] for t in taken] == [b"Exif"] and not exif_box(j)
    assert com._drop_exif_boxes(j) == []
    com._put_boxes_back(j, taken)
    assert j.read_bytes() == before
    bare = tmp_path / "bare.jxl"
    bare.write_bytes(b"\xff\x0a" + b"x" * 50)
    assert com._drop_exif_boxes(bare) == []




# ------------------------------------------------ killed in one of the new steps

_CHILD = """
import os, sys
sys.path.insert(0, sys.argv[1])
script, where = sys.argv[2], sys.argv[3]
import importlib
m = importlib.import_module(script)
c = m._common
end = lambda *a, **k: os._exit(77)
if where == "before_the_note":
    m._patch_plain_notes = end
elif where == "note_half_written":            # its bytes appended, the pointer not changed
    real = m._patch_plain_notes
    def patch(path, plans):
        os.fsync = lambda fd: os._exit(77)
        return real(path, plans)
    m._patch_plain_notes = patch
elif where == "note_not_read_back":
    real = m._patch_plain_notes
    def patch(path, plans):
        c._verify_patched = end
        return real(path, plans)
    m._patch_plain_notes = patch
elif where == "before_the_mark":
    m._leftout_tokens_for = lambda t: os._exit(77) if m._LEFTOUT_TOKENS else []
elif where == "exif_out":
    real = c._drop_exif_boxes
    c._drop_exif_boxes = lambda p: (real(p), os._exit(77))
elif where == "exif_back":
    real = c._put_boxes_back
    c._put_boxes_back = lambda p, t: (real(p, t), os._exit(77))
sys.argv = [script + ".py"] + sys.argv[4:]
sys.exit(m.main())
"""


def _killed(tmp, script, where, *args):
    """Run `script` in a child that ends itself, without any clean-up, at
    `where`."""
    r = subprocess.run([sys.executable, "-c", _CHILD, str(SCRIPTS), script, where,
                        *map(str, args)], stdin=subprocess.DEVNULL, capture_output=True,
                       timeout=600, env=env(tmp))
    assert r.returncode == 77, (r.returncode, r.stdout[-1500:], r.stderr[-1500:])


@needs_tools
@pytest.mark.parametrize("where", ["before_the_note", "note_half_written",
                                   "note_not_read_back"])
def test_a_decode_killed_at_the_note(tmp_path, where):
    """The TIFF that was there stays, nothing half made carries its name, and
    the next run makes it whole."""
    r = Round(tmp_path, {"scan": tiff([page("Canon", "lsi1", full=True), page()])})
    assert r.archive() == 0 and r.decode() == 0
    t = r.back / "scan.tif"
    old = t.read_bytes()
    _killed(tmp_path, "jxl_tiff_decoder", where, r.jxl, r.back, "--workers", "1", "--overwrite")
    assert t.read_bytes() == old and len(r.jxls("scan")) == 2
    t.unlink()
    _killed(tmp_path, "jxl_tiff_decoder", where, r.jxl, r.back, "--workers", "1")
    assert not t.exists()
    assert r.decode() == 0, r.dec_out[-3000:]
    assert not r.differences("scan")


@needs_tools
def test_a_decode_killed_between_exiftool_and_the_note_with_staging(tmp_path):
    """The one moment a TIFF looks finished and is not: ExifTool wrote the
    marks, the note is not in yet. In staging or beside its place, no file
    without the note may carry the final name."""
    r = Round(tmp_path, {"scan": tiff([page("Canon", "lsi1"), page()])})
    assert r.archive() == 0
    stage = tmp_path / "staging [1]"
    args = (r.jxl, tmp_path / HOSTILE / "back", "--workers", "1", "--staging", stage)
    _killed(tmp_path, "jxl_tiff_decoder", "before_the_note", *args)
    left = [p.name for p in tmp_path.rglob("*.tif") if p.parent not in (r.src, r.keep)]
    assert all(n != "scan.tif" for n in left), left
    assert r.decode("--staging", stage) == 0, r.dec_out[-3000:]
    assert not r.differences("scan")


@needs_tools
def test_an_encode_killed_before_the_mark(tmp_path):
    """No JXL without its mark carries the final name; the TIFF stays."""
    r = Round(tmp_path, {"scan": tiff([page("Canon", "blob")], high=True)})
    _killed(tmp_path, "jxl_tiff_encoder", "before_the_mark", r.src, r.jxl, "--distance", "0",
            "--delete-source", *ENC)
    assert (r.src / "scan.tif").exists() and not r.jxls("scan")
    r.archive()
    assert (r.src / "scan.tif").exists()
    assert [t for t in relation(r.jxls("scan")[0]) if t.startswith(LEFT)]


@needs_tools
@pytest.mark.parametrize("where", ["exif_out", "exif_back"])
def test_a_restamp_killed_with_the_exif_out(tmp_path, where):
    r = Round(tmp_path, {"scan": tiff([page("Canon", "lsi1")])})
    assert r.archive(delete=False) == 0
    j = r.jxls("scan")[0]
    before = j.read_bytes()
    _renamed(r)
    _killed(tmp_path, "jxl_tiff_encoder", where, r.src, r.jxl, "--distance", "0",
            "--restamp-moved", *ENC)
    assert j.read_bytes() == before
    assert r.archive("--restamp-moved", delete=False) == 0, r.out[-3000:]
    assert exif_box(j) and jxl_note(j, tmp_path) == LSI1
    assert r.jxls("scan") == [j]
