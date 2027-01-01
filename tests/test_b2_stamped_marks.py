"""3.0.0-beta2: a mark that was put on a JXL later proves nothing about the TIFF.

`--provenance adopt` stamps an old JXL as the archive of the TIFF of its name; with
--no-adopt-scan, or by an earlier version, without a real proof. Every later run took
that stamp for the word of the encode and deleted: the same command twice, or a plain
--delete-skipped, 6 of 6 dark scans whose JXL was another photo's.

Now the gate tells a stamp from the marks an encode writes with its picture
(_common._stamped_later: the History, the order of the marks, `jxlphoto-stamped`), and
where it is a stamp, or cannot be told, the picture is asked, as in the run that adopts.
"""
import json
import shutil

import numpy as np
import pytest

import test_v300_k3_set_aside as S
from _r130_helpers import (DELETE, FAST, HOSTILE, load, needs_tools, relation, run, summary, tag)
from test_b2_picture_proof import ADOPT, ENC, HERE, old_archive, picture, put, shas

com = load("jxl_photo_common")
enc = load(ENC)
THERE = HERE + ("--sync", "--summary-json")
PLAIN = THERE + (*DELETE, "--delete-skipped")
STAMP = "jxlphoto-stamped:adopt"
DARK = {"0001.tif": "dark negative", "0002.tif": "dark negative in a bright holder"}


def shot(seed, kinds=DARK):
    return {n: [picture(k, seed)] for n, k in kinds.items()}


def tiffs(tmp, photos):
    d = tmp / HOSTILE / "TIFF"
    for n, pages in photos.items():
        put(d / n, *pages)
    return d


def stamp(tmp, d, out, by, *flags):
    """adopt without the scan and without --delete-skipped; "before": as v2.31.3 left it,
    the two marks at the end and no word of their own."""
    rc, log = run(tmp, ENC, d, out, *HERE, *ADOPT, "--no-adopt-scan", *flags)
    assert rc == 0 and "ADOPTED without proof" in log, log[-3000:]
    for j in out.glob("*.jxl"):
        if by == "before":
            tag(j, f"-XMP-dc:Relation-={STAMP}")
        assert [m.split(":")[0] for m in relation(j)][-2 - (by == "now"):] == [
            "jxlphoto-src", "jxlphoto-srcsum", *(["jxlphoto-stamped"] if by == "now" else [])]


# ------------------------------------------------------------------ told from the file

OURS = {"SoftwareAgent": "jxl-photo 2.31.3 (https://x) with libjxl 0.13.0", "Action": "converted",
        "Parameters": "jxl_tiff_encoder: from image/tiff to image/jxl | gen=1 | cjxl d=0.1 e=7"}
V213 = {**OURS, "SoftwareAgent": "jxl-photo 2.13.0 (https://x)",
        "Parameters": "jxl_tiff_encoder: from image/tiff to image/jxl"}
AGAIN = {**OURS, "Parameters": "jxl_recompressor: from image/jxl to image/jxl | gen=2 | cjxl d=0.1 e=7"}
BACK = {**OURS, "Parameters": "jxl_tiff_decoder: from image/jxl to image/tiff"}
PNG = {**OURS, "Parameters": "jxl_jpeg_transcoder: from image/png to image/jxl"}
PS = {"SoftwareAgent": "Adobe Photoshop", "Parameters": "from image/tiff to image/jxl"}
D, O, A, Z, C, G = ("jxlphoto-depth:16", "jxlphoto-origin:tiff16", "jxlphoto-src:" + "a" * 16,
                    "jxlphoto-srcsum:" + "b" * 16, "jxlphoto-codesum:" + "c" * 32,
                    "jxlphoto-grayscale")


@pytest.mark.parametrize("marks,history,stamped", [
    ([D, O, A, Z, C, G], [OURS], False),
    ([D, O, A, Z], V213, False),                                # one entry is no list
    ([D, A, Z], [PS, V213, PS], False),
    (["my own note", D, O, A, Z, C], [OURS, AGAIN, AGAIN], False),  # recompressed
    ([D, O, Z, C, A], [OURS], False),                           # --restamp-moved
    ([D, O, A, Z, C], [OURS, BACK, OURS], False),               # decoded, encoded again
    ([D, O, A, Z, C], None, True),                              # its history is gone
    ([D, A, Z], [], True),                                      # v2.0 to v2.12
    ([D, A, Z], [PS], True),
    ([D, O, A, Z, C], [AGAIN], True),
    ([D, O, A, Z, C], [OURS, BACK], True),                      # by another program since
    ([D, O, A, Z, C], [PNG], True),
    ([D, O, A, Z, C], [{**OURS, "Parameters": ""}], True),
    ([D, O, A, Z, C], ["OURS"], True),
    ([D, O, C, A, Z], [OURS], True),                            # appended to an encode's
    ([D, G, A, Z], [V213], True),
    ([D, O, "jxlphoto-derived:keep@long6000/d0.1e7s", A, Z], [OURS, AGAIN], True),  # a copy's
    ([A, Z], [OURS], True),
    ([A, Z, D], [OURS], True),
    ([D, O, A, Z, C, STAMP], [OURS], True),
    ([D, O, A, Z, Z, C], [OURS], True),
    ([D, O, A, C], [OURS], True),
    (Z, [OURS], True),
    (None, [OURS], True),
])
def test_told_from_the_marks_and_the_history(marks, history, stamped):
    assert com._stamped_later(enc, marks, history) is stamped


@needs_tools
def test_what_the_encoder_writes_is_never_a_stamp(tmp_path):
    """Its own masters, of every kind, keep the gate they have: also without a visible
    record, after --restamp-moved and recompressed."""
    photos = {"rgb.tif": [picture("as it is", 1)], "grey.tif": [picture("grey dark negative", 1)],
              "pages.tif": [picture("8 bits", 1), picture("as it is", 2)]}
    d = tiffs(tmp_path, photos)
    tag(d / "rgb.tif", "-XMP-dc:Relation+=my own note", "-XMP-xmpMM:History+={Action=saved}")
    kinds = {"plain": (), "off": ("--encode-tag", "off"), "title": ("--encode-tag", "title")}
    for k, flags in kinds.items():
        rc, log = run(tmp_path, ENC, d, tmp_path / k, *HERE, *flags)
        assert rc == 0, log[-3000:]
    d.rename(tmp_path / "moved")
    rc, log = run(tmp_path, ENC, tmp_path / "moved", tmp_path / "plain", *HERE, "--restamp-moved")
    assert rc == 0 and log.count("record now names") == 4, log[-3000:]
    rc, log = run(tmp_path, "jxl_recompressor", tmp_path / "off", tmp_path / "small", "--mode", "0",
                  "--distance", "1", *FAST)
    assert rc == 0, log[-3000:]
    jxls = [j for k in ("plain", "off", "title", "small") for j in (tmp_path / k).glob("*.jxl")]
    assert len(jxls) == 16
    enc._read_encode_distance_batch(jxls)
    assert not [j for j in jxls if enc._only_a_mark(j)]
    assert enc._gate_check_args(str(tmp_path / "moved" / "rgb.tif"), jxls[0], "skipped") == (
        enc._distance_for(str(tmp_path / "moved" / "rgb.tif")), {})
    tag(jxls[0], "-XMP-xmpMM:History=")
    enc._read_encode_distance_batch(jxls)
    assert [j for j in jxls if enc._only_a_mark(j)] == [jxls[0]]
    assert enc._gate_check_args("x.tif", jxls[0], "skipped")[1]["proof"]
    assert enc._gate_check_args("x.tif", jxls[0], "ok")[1] == {}


@needs_tools
def test_the_word_of_a_stamp(tmp_path):
    """It stays with the JXL and in a re-encode of it; a TIFF or a smaller copy made from
    it says nothing of the kind."""
    out = old_archive(tmp_path, shot(1))
    d = tiffs(tmp_path, shot(1))
    stamp(tmp_path, d, out, "now")
    for script, to, flags in (
            ("jxl_recompressor", "again", ("--distance", "0.5")),
            ("jxl_recompressor", "small", ("--distance", "1", "--resize-long", "200")),
            ("jxl_tiff_decoder", "tiff", ()),
            ("jxl_jpeg_transcoder", "png", ("--force-convert", "--decode", "--format", "png"))):
        rc, log = run(tmp_path, script, out, tmp_path / to, "--mode", "0", *flags,
                      *(FAST if script == "jxl_recompressor" else ("--workers", "2")))
        assert rc == 0, log[-3000:]
        made = [f for f in (tmp_path / to).iterdir() if f.stem in ("0001", "0002")]
        assert len(made) == 2, log[-3000:]
        assert [STAMP in relation(f) for f in made] == [to == "again"] * 2, to
    rc, log = run(tmp_path, ENC, tmp_path / "tiff", tmp_path / "new", *HERE)
    assert rc == 0 and not [j for j in (tmp_path / "new").glob("*.jxl") if STAMP in relation(j)]


# ------------------------------------------------------------------ the delete

@needs_tools
@pytest.mark.parametrize("by", ["now", "before"])
def test_a_stamp_never_deletes_a_dark_scan(tmp_path, by):
    out, d = old_archive(tmp_path, shot(1)), tiffs(tmp_path, shot(2))
    was = shas(d)
    if by == "now":                                             # the same command, twice
        for n in (1, 2):
            rc, log = run(tmp_path, ENC, d, out, *HERE, *ADOPT, "--no-adopt-scan", "--delete-skipped")
            assert shas(d) == was, (n, log[-3000:])
    else:
        stamp(tmp_path, d, out, by)
    stamped = shas(out)
    rc, log = run(tmp_path, ENC, d, out, *PLAIN, "--dry-run")
    assert "the JXL of 2 of them got its mark later" in " ".join(log.split()), log[-3000:]
    for flags in (PLAIN, PLAIN + ("--provenance", "content"), PLAIN + ("--provenance", "adopt")):
        rc, log = run(tmp_path, ENC, d, out, *flags)
        assert rc == 0 and shas(d) == was and shas(out) == stamped, log[-3000:]
        flat = " ".join(log.split())
        assert {e["file"].replace("\\", "/").rsplit("/", 1)[-1]
                for e in summary(log)["not_perfect"]} == set(DARK)
        assert "its mark was put on it by --provenance adopt" in flat
        assert "give the TIFF another name, move that JXL to another folder, or choose another output folder" in flat
        assert "VERIFY_ROUNDTRIP = False" not in flat
        assert all(n.replace(".tif", ".jxl") in log for n in DARK)


@needs_tools
@pytest.mark.parametrize("by", ["now", "before"])
@pytest.mark.parametrize("distance", ["0.1", "0"], ids=["lossy", "lossless"])
def test_a_photos_own_archive_still_lets_it_go(tmp_path, by, distance):
    kinds = {**DARK, "0003.tif": "as it is", "0004.tif": "film edge", "0005.tif": "grey dark negative"}
    out, d = old_archive(tmp_path, shot(1, kinds), distance), tiffs(tmp_path, shot(1, kinds))
    stamp(tmp_path, d, out, by)
    assert len(shas(d)) == 5
    rc, log = run(tmp_path, ENC, d, out, *PLAIN)
    assert rc == 0 and not shas(d) and len(shas(out)) == 5, log[-3000:]


@needs_tools
@pytest.mark.parametrize("by", ["now", "before"])
def test_a_small_part_worked_on_since_keeps_the_tiff(tmp_path, by):
    """The proof does not see it; the floor of a part does (23 dB, as for any master)."""
    a = np.tile(picture("as it is", 1), (3, 3, 1))              # its parts are 180 x 270
    out = old_archive(tmp_path, {"0003.tif": [a]})
    a = a.copy()
    a[704:768, 1088:1152] = np.clip(a[704:768, 1088:1152] + 16000.0, 0, 65535)
    photos = {"0003.tif": [a]}
    d = tiffs(tmp_path, photos)
    stamp(tmp_path, d, out, by)
    was = shas(d)
    rc, log = run(tmp_path, ENC, d, out, *PLAIN)
    assert rc == 0 and shas(d) == was and "a part of the picture is not the same" in log, log[-3000:]


@needs_tools
@pytest.mark.parametrize("by", ["now", "before"])
def test_a_lossless_run_keeps_the_tiff_of_a_lossy_one(tmp_path, by):
    """As it does with an encode's own marks: film scans and 8-bit TIFFs are kept without
    loss unless the user says otherwise."""
    photos = shot(1, {"0003.tif": "as it is"})
    out, d = old_archive(tmp_path, photos), tiffs(tmp_path, photos)
    stamp(tmp_path, d, out, by)
    was, lossless = shas(d), [x for x in PLAIN]
    lossless[lossless.index("--distance") + 1] = "0"
    rc, log = run(tmp_path, ENC, d, out, *lossless)
    assert rc == 0 and shas(d) == was and "pixel-identical" in log, log[-3000:]


@needs_tools
def test_a_lossless_one_of_another_photo_by_equality(tmp_path):
    out, d = old_archive(tmp_path, shot(1), "0"), tiffs(tmp_path, shot(2))
    stamp(tmp_path, d, out, "before")
    was = shas(d)
    rc, log = run(tmp_path, ENC, d, out, *PLAIN)
    assert rc == 0 and shas(d) == was and "pixel-identical" in log, log[-3000:]


@needs_tools
def test_a_file_of_two_pages(tmp_path):
    """One page behind another photo's JXL keeps the whole TIFF; its own archive lets it go."""
    a, b, c = (picture("dark negative", s) for s in (1, 2, 3))
    two = ("--multipage-mode", "split_all")
    out = old_archive(tmp_path, {"0001.tif": [a, b], "0002.tif": [a, b]}, split=True)
    d = tiffs(tmp_path, {"0001.tif": [a, c], "0002.tif": [a, b]})
    stamp(tmp_path, d, out, "before", *two)
    rc, log = run(tmp_path, ENC, d, out, *PLAIN, *two)
    assert rc == 0 and list(shas(d)) == ["0001.tif"], log[-3000:]


@needs_tools
def test_a_master_of_ours_whose_history_an_editor_dropped(tmp_path):
    """Nobody can tell it from a stamp: its picture is asked, and it is the TIFF's own."""
    d, out = tiffs(tmp_path, shot(1)), tmp_path / "JXL"
    assert run(tmp_path, ENC, d, out, *HERE)[0] == 0
    for j in out.glob("*.jxl"):
        tag(j, "-XMP-xmpMM:History=", "-XMP-dc:Description=cjxl d=0.1 e=1")
    rc, log = run(tmp_path, ENC, d, out, *PLAIN)
    assert rc == 0 and not shas(d), log[-3000:]
    # All of its XMP gone: no mark, no proof, as ever.
    d = tiffs(tmp_path, shot(1))
    for j in out.glob("*.jxl"):
        tag(j, "-XMP:all=")
    rc, log = run(tmp_path, ENC, d, out, *PLAIN)
    assert len(shas(d)) == 2, log[-3000:]


@needs_tools
def test_an_ordinary_master_is_not_asked(tmp_path, monkeypatch):
    """What an encode left behind (a delete that failed) goes as before: a dark scan
    whose picture could not be proven, but whose JXL was made from these very bytes."""
    faint = {"0001.tif": [picture("dark negative", 1) // 8]}
    d, out = tiffs(tmp_path, faint), tmp_path / "JXL"
    assert run(tmp_path, ENC, d, out, *HERE)[0] == 0
    j = out / "0001.jxl"
    assert not enc._verify_roundtrip_page(d / "0001.tif", 0, j, .1, min_psnr=35, proof=True)[0]
    rc, log = run(tmp_path, ENC, d, out, *PLAIN)
    assert rc == 0 and not shas(d), log[-3000:]


@needs_tools
@pytest.mark.parametrize("setting", ["VERIFY_ROUNDTRIP = False", "MASTER_MAX_DISTANCE = None"])
def test_no_setting_lets_a_stamp_be_believed(tmp_path, monkeypatch, setting):
    """The check of the pixels switched off is a choice about what an encode wrote."""
    out, d = old_archive(tmp_path, shot(1)), tiffs(tmp_path, shot(2))
    stamp(tmp_path, d, out, "before")
    own = {"0003.tif": [picture("dark negative", 1)]}
    tiffs(tmp_path, own)
    rc, log = run(tmp_path, ENC, d / "0003.tif", out, *HERE)
    assert rc == 0, log[-3000:]
    copy = tmp_path / "scripts"
    copy.mkdir()
    for f in S.REPO.glob("jxl_*.py"):
        shutil.copyfile(f, copy / f.name)
    s = (copy / f"{ENC}.py").read_text("utf-8")
    name = setting.split(" ")[0]
    line = next(x for x in s.split("\n") if x.startswith(f"{name} = "))
    (copy / f"{ENC}.py").write_text(s.replace(line, setting, 1), "utf-8")
    monkeypatch.setitem(run.__globals__, "SCRIPTS", copy)
    rc, log = run(tmp_path, ENC, d, out, *PLAIN)
    assert rc == 0 and sorted(shas(d)) == sorted(DARK), log[-3000:]


@needs_tools
def test_the_original_of_an_imperfect_photo_does_not_leave_for_a_stamp(tmp_path):
    """--move-originals: the mark that lets an original go asks the same (the gate's own
    arguments, _release_pixel_problem)."""
    out = old_archive(tmp_path, shot(1))
    for seed, leaves in ((2, False), (1, True)):
        d = tiffs(tmp_path, shot(seed))
        for j in out.glob("*.jxl"):
            enc._read_encode_distance_batch([j])
            assert enc._only_a_mark(j)
            t = d / j.with_suffix(".tif").name
            why = enc._release_pixel_problem(str(t), [((str(t), 0), "skipped", str(j), None)])
            assert (why is None) is leaves, why


@S.windows
@pytest.mark.parametrize("own", [True, False], ids=["its own", "another's"])
def test_free_up_space_and_delete_for_good(tmp_path, own):
    """Set aside, and deleted for good later: both ask the picture where the mark is a
    stamp (here: the marks of b.tif, put on its own JXL or on a's)."""
    lib = tmp_path / "lib"
    t, j = lib / "_EXPORT" / "TIFF16", lib / "_EXPORT" / "16B_JXL"
    for n, seed in (("a", 1), ("b", 2)):
        put(t / f"{n}.tif", picture("dark negative", seed))
    here = [*S.MODE, "--distance", "0.1", "--scan-distance", "same"]
    S._run(tmp_path, f"{ENC}.py", lib, *here)
    a, b = j / "a.jxl", j / "b.jxl"
    before = b.read_bytes()

    def mine(m):
        return m.startswith(("jxlphoto-src:", "jxlphoto-srcsum:"))
    marks = [m for m in S._marks(b) if mine(m)]

    def stamped():
        if not own:
            shutil.copyfile(a, b)
        S._set_marks(b, [m for m in S._marks(b) if not mine(m)] + marks)

    def look():
        out, d = S._look(tmp_path, f"{ENC}.py", lib, *here, "--sync")
        return out, d, S._photos(d)
    stamped()
    out, d, photos = look()
    assert photos["b.tif"]["why"] == ""                         # a look opens no picture
    S._run(tmp_path, f"{ENC}.py", "--set-aside", out, code=None)
    assert not (t / "a.tif").exists() and (t / "b.tif").exists() is not own
    folders = [S._folder(d)]
    if not own:                             # it left behind its own JXL; that was stamped over later
        b.write_bytes(before)
        out, d, _p = look()
        S._run(tmp_path, f"{ENC}.py", "--set-aside", out)
        assert not (t / "b.tif").exists()
        stamped()
        folders.append(S._folder(d))
    for n, folder in enumerate(folders):
        out = tmp_path / f"erase{n}.json"
        S._run(tmp_path, f"{ENC}.py", "--set-aside-delete", folder, "--set-aside-look", out, code=None)
        ready = sum(not p["why"] for p in json.loads(out.read_text("utf-8"))["photos"])
        if ready:
            S._run(tmp_path, f"{ENC}.py", "--set-aside-delete", folder, "--only", out,
                   "--photos", ready, code=None)
    assert [f.name for f in tmp_path.rglob("*.tif")] == ([] if own else ["b.tif"])
