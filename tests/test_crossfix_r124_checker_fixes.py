"""Round 124's check (2026-12-10): what the checker found in 2.31.1-dev24 and
the fixes that went into the same version.

- M-1: a maker note of the JXL's size that ExifTool did not rebuild passes
  only when every byte that differs lies in an offset it moved with the note
  (_maker_note_relocated). One offset out of range, the last value byte or
  one letter of a text changed passed while ExifTool's reading stayed the
  same (Olympus C5050Z): now the file's error / an unexpected difference,
  the JXL kept. A rebuilt note (another size) is judged by ExifTool's
  reading alone: a known limit.

Real cjxl, djxl and exiftool in a hostile folder (Japanese, [ ], a space,
%); the camera's own file comes from the owner's fixtures.
"""
import shutil
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_crossfix_r117_metadata_verifier import (  # noqa: E402
    HOSTILE, OWNER, SCRIPTS, _TOOLS, _load, _run)
from test_crossfix_r119_checker_fixes import (  # noqa: E402
    Tag, _fake_readings, _fake_tiff_note, _ifd_note, _plans)

needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason="needs cjxl, djxl, exiftool")


def _dec():
    return _load("jxl_tiff_decoder")


# ------------------------------------------------- M-1: the rule, without files
def _moved(note, at, delta, bo="<"):
    """The note's bytes with its one inner offset (at 2+12+8) grown by delta."""
    v = bytearray(note)
    old = struct.unpack_from(bo + "I", v, 2 + 12 + 8)[0]
    struct.pack_into(bo + "I", v, 2 + 12 + 8, (old + delta) & 0xFFFFFFFF)
    return v


@pytest.mark.parametrize("plant", ["none", "offset_out_of_range", "last_byte", "one_letter"])
def test_M_1_a_same_size_note_differs_only_in_its_moved_offsets(monkeypatch, plant):
    dec = _dec()
    c = dec._common
    note, at = _ifd_note(5000)
    a = Tag(7, len(note), note, 5000, len(note))
    v = _moved(note, at, 4000)
    if plant == "offset_out_of_range":
        v = _moved(note, at, 0x00400000)
    elif plant == "last_byte":
        v[-1] ^= 0x55
    elif plant == "one_letter":
        v[at + 1] = ord("Z")
    b = Tag(7, len(v), bytes(v), 9000, len(v))
    _fake_tiff_note(monkeypatch, c, b)
    # ExifTool reads the same values on both sides: it reads no unknown tag
    # and no offset it does not follow -- which is how the plants passed.
    same = {"MakerNotes:Olympus:Quality": "2"}
    _fake_readings(monkeypatch, c, same, dict(same))
    got = dec._maker_notes_landed("t.tif", _plans(a))
    if plant == "none":
        assert got is None
    else:
        assert got == ("page 0: the maker note has the JXL's size but bytes other than "
                       "its moved offsets differ"), got


@pytest.mark.parametrize("plant", ["none", "last_byte"])
def test_M_1_exiftool_s_own_repair_of_a_note_passes(monkeypatch, plant):
    """ExifTool repairs a malformed note when it copies it, at the same size
    (a Casio entry of count 0 given its value): the TIFF's note is then
    ExifTool's extraction of the JXL's (`-b -MakerNotes`), moved. That
    passes; one byte more changed after the copy does not."""
    dec = _dec()
    c = dec._common
    note, at = _ifd_note(5000)
    a = Tag(7, len(note), note, 5000, len(note))
    repaired = bytearray(note)
    repaired[at + 2] ^= 0x21                     # what ExifTool's repair changed
    v = _moved(bytes(repaired), at, 4000)
    if plant == "last_byte":
        v[-1] ^= 0x55
    b = Tag(7, len(v), bytes(v), 9000, len(v))
    _fake_tiff_note(monkeypatch, c, b)
    same = {"MakerNotes:Olympus:Quality": "2"}
    _fake_readings(monkeypatch, c, same, dict(same))
    asked = []
    monkeypatch.setattr(c, "_exif_blob_via_exiftool",
                        lambda g, path, tag="Exif": asked.append((path, tag)) or bytes(repaired))
    got = dec._maker_notes_landed("t.tif", _plans(a))
    assert asked == [("x.jxl", "MakerNotes")]
    if plant == "none":
        assert got is None, got
    else:
        assert got == ("page 0: the maker note has the JXL's size but bytes other than "
                       "its moved offsets differ"), got


def test_M_1_an_extraction_that_fails_is_no_proof(monkeypatch):
    dec = _dec()
    c = dec._common
    note, at = _ifd_note(5000)
    a = Tag(7, len(note), note, 5000, len(note))
    v = _moved(note, at, 4000)
    v[at + 2] ^= 0x21
    _fake_tiff_note(monkeypatch, c, Tag(7, len(v), bytes(v), 9000, len(v)))
    same = {"MakerNotes:Olympus:Quality": "2"}
    _fake_readings(monkeypatch, c, same, dict(same))

    def fails(g, path, tag="Exif"):
        raise c._RawTiffError("could not be read")
    monkeypatch.setattr(c, "_exif_blob_via_exiftool", fails)
    assert "moved offsets differ" in dec._maker_notes_landed("t.tif", _plans(a))


def test_M_1_a_rebuilt_note_is_still_judged_by_the_reading(monkeypatch):
    """Another size: ExifTool rebuilt it -- no exact rule (the known limit),
    the reading decides as in round 119."""
    dec = _dec()
    c = dec._common
    a = Tag(7, 40, b"\x01" + b"A" * 39, 300, 40)
    _fake_tiff_note(monkeypatch, c, Tag(7, 36, b"B" * 36, 900, 36))
    same = {"MakerNotes:Olympus:Quality": "2"}
    _fake_readings(monkeypatch, c, same, dict(same))
    assert dec._maker_notes_landed("t.tif", _plans(a)) is None


# ------------------------------------- M-1: the checker's C5050Z, end to end
C5050Z = OWNER / "TIFF16_varied" / "C5050Z_omworkspace_srgb_iptc__P1010028.tif"

_PLANTER = r'''
import os, re, shutil, struct, sys
sys.path.insert(0, sys.argv[1])
what, keep = sys.argv[2], sys.argv[3]
sys.argv = ["jxl_tiff_decoder.py"] + sys.argv[4:]
import jxl_tiff_decoder as dec
c = dec._common
orig = dec._maker_notes_landed


def planted(tiff, plans):
    bo, dirs = c._exif_dirs(tiff, 0)
    t = dirs["ExifIFD"][37500]
    v = bytearray(t.value)
    if what == "ptr1":
        pos, val, order = c._maker_note_pointer_fields(bytes(v), bo)[0]
        v[pos:pos + 4] = struct.pack(order + "I", (val + 0x00400000) & 0xFFFFFFFF)
    elif what == "value":
        i = max(k for k in range(len(v)) if v[k] not in (0, 0xFF))
        v[i] ^= 0x55
    elif what == "swapstr":
        m = max(re.finditer(rb"[A-Za-z0-9 .:-]{6,}", bytes(v)), key=lambda m: len(m.group()))
        v[m.start() + 1] = ord("Z") if v[m.start() + 1] != ord("Z") else ord("Y")
    with open(tiff, "r+b") as f:
        f.seek(t.offset)
        f.write(bytes(v))
    shutil.copy2(tiff, keep)
    return orig(tiff, plans)


dec._maker_notes_landed = planted
dec.main()
'''


@needs_tools
@pytest.mark.skipif(not C5050Z.is_file(), reason="the owner's fixtures")
def test_M_1_the_checker_s_c5050z_plants_keep_the_jxl(tmp_path):
    root = tmp_path / HOSTILE
    (root / "tif").mkdir(parents=True)
    shutil.copy2(C5050Z, root / "tif" / C5050Z.name)
    rc, log = _run(root, "jxl_tiff_encoder.py", root / "tif", root / "m", "--mode", "0",
                   "--distance", "0", "--effort", "3", "--no-preflight", "--workers", "1")
    assert rc == 0, log
    master = next((root / "m").rglob("*.jxl"))
    planter = tmp_path / "planter.py"
    planter.write_text(_PLANTER, encoding="utf-8")
    dec = _dec()
    c = dec._common
    for what in ("ptr1", "value", "swapstr"):
        d = root / what
        (d / "m").mkdir(parents=True)
        jxl = d / "m" / master.name
        shutil.copy2(master, jxl)
        keep = d / "planted.tif"
        rc, log = _run_planter(d, planter, what, keep, d)
        assert jxl.is_file(), f"{what}: the JXL went\n{log}"
        assert rc != 0, log
        assert "bytes other than its moved offsets differ" in log, log
        # The verifier, on the planted TIFF against the master: the same rule.
        diffs = c._metadata_diff(dec._G, str(master), str(keep), "jxl->tiff")
        mn = [x for x in diffs if x[0] == "MakerNotes"]
        assert any(x[2] == "bytes" and "bytes other than its moved offsets differ" in x[3]
                   for x in mn), (what, diffs)
        _rep, bad = c._metadata_verdicts(dec._G, "jxl->tiff", [(0,) + tuple(x) for x in diffs],
                                         keep, master)
        assert any(u[1] == "MakerNotes" for u in bad), (what, bad)


# Two camera JPEGs whose stored maker note ExifTool repairs when it copies
# it, at the same size (a Casio note with an entry of count 0; a Panasonic
# note another program wrote over): the real-file stages of the fix pass
# made them the decoder's error before _maker_note_exiftool_copy.
_REPAIRED_NOTES = [OWNER / "JPEG_varied" / "mpf_camera__CIMG1033.JPG",
                   OWNER / "JPEG_varied" / "fx80_mpo_440_xmp__P1000502.JPG"]


@needs_tools
@pytest.mark.skipif(not all(p.is_file() for p in _REPAIRED_NOTES), reason="the owner's fixtures")
def test_M_1_a_note_exiftool_repairs_decodes_and_deletes(tmp_path):
    root = tmp_path / HOSTILE
    (root / "j").mkdir(parents=True)
    for p in _REPAIRED_NOTES:
        shutil.copy2(p, root / "j" / ("写 [n] " + p.name))
    rc, log = _run(root, "jxl_jpeg_transcoder.py", root / "j", "--force-convert", "--distance",
                   "1", "--from-jpeg", "--mode", "1", "--workers", "1")
    assert rc == 0, log
    jxls = sorted((root / "j").rglob("*.jxl"))
    assert len(jxls) == 2, log
    (root / "in").mkdir()
    for j in jxls:
        shutil.move(str(j), root / "in" / j.name)
    rc, log = _run(root, "jxl_tiff_decoder.py", root / "in", root / "out", "--mode", "0",
                   "--workers", "1", "--no-preview", "--delete-source", "--delete-confirm-off")
    assert rc == 0, log
    assert "moved offsets differ" not in log, log
    assert len(list((root / "out").rglob("*.tif"))) == 2, log
    assert not list((root / "in").rglob("*.jxl")), log


def _run_planter(root, planter, what, keep, d):
    import os
    import subprocess
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(root / "logs"), "JXLPHOTO_SETTINGS": "",
           "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
           "APPDATA": str(root / "appdata")}
    r = subprocess.run([sys.executable, str(planter), str(SCRIPTS), what, str(keep), str(d / "m"),
                        str(d / "t"), "--mode", "0", "--workers", "1", "--no-preview",
                        "--delete-source", "--delete-confirm-off"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600, env=env, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


# ------------------------------------------------------------------- B-1
def _two_page_tiff(folder, name="\u5199 [p] (1).tif"):
    import numpy as np
    import tifffile
    with tifffile.TiffWriter(str(folder / name)) as tw:
        for i in range(2):
            px = np.random.default_rng(i).integers(0, 65535, (48, 64, 3), dtype=np.uint16)
            tw.write(px, photometric="rgb", metadata=None,
                     extratags=[(271, "s", 0, "TestCam", True), (272, "s", 0, f"Model {i}", True),
                                (315, "s", 0, f"Artist {i}", True)])
    return folder / name


def _exiftool(*args):
    import subprocess
    r = subprocess.run(["exiftool", "-charset", "filename=utf8", *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


@needs_tools
@pytest.mark.parametrize("plant", ["control", "page1_lost", "page1_changed"])
def test_B_1_delete_skipped_judges_every_page_of_an_existing_tiff(tmp_path, plant):
    """The decoder's --delete-skipped compared page 0 of an existing
    multi-page TIFF only: a tag lost or changed on page 1 let both JXLs go."""
    d = tmp_path / HOSTILE
    d.mkdir()
    t = _two_page_tiff(d)
    rc, log = _run(d, "jxl_tiff_encoder.py", d, "--mode", "1", "--distance", "0", "--effort", "1",
                   "--no-preflight", "--multipage-mode", "split")
    assert rc == 0, log
    t.unlink()
    js = sorted((d / "converted_jxl").glob("*.jxl"))
    assert len(js) == 2, js
    out = d / "back [t]"
    dec_args = ["--mode", "0", "--workers", "1", "--no-preview"]
    rc, log = _run(d, "jxl_tiff_decoder.py", js[0].parent, out, *dec_args)
    assert rc == 0, log
    back = sorted(out.glob("*.tif"))[0]
    if plant != "control":
        tag = ["-IFD1:Artist="] if plant == "page1_lost" else ["-IFD1:Model=Other"]
        plain = tmp_path / "plain.tif"          # ExifTool globs the folder's [ ]
        shutil.copy2(back, plain)
        r, o = _exiftool("-overwrite_original", "-api", "NoMandatory=1", *tag, plain)
        assert r == 0, o
        shutil.copyfile(plain, back)
    rc, log = _run(d, "jxl_tiff_decoder.py", js[0].parent, out, *dec_args,
                   "--delete-source", "--delete-skipped", "--delete-confirm-off")
    if plant == "control":
        assert not any(j.exists() for j in js), log
    else:
        assert all(j.exists() for j in js), log
        assert "page 1" in log and ("Artist" in log or "315" in log or "Model" in log
                                    or "272" in log), log


# ------------------------------------------------------------------- N-1
def test_N_1_an_unknown_route_fails_closed(monkeypatch, tmp_path):
    """A route that is not a key of _METADATA_ENFORCE (a typo, a new caller)
    is enforced: its differences are the file's error, never waved through."""
    dec = _dec()
    c = dec._common
    route = "tiff->webp"
    assert route not in c._METADATA_ENFORCE
    monkeypatch.setattr(c, "_metadata_diff", lambda g, s, d, r, sp=0, dp=0: [
        ("IFD0", 315, "lost", "planted")])
    src, dst = tmp_path / "s.jxl", tmp_path / "d.tif"
    with pytest.raises(c._MetadataMismatch):
        c._metadata_check(dec._G, src, dst, route)
    got = c._metadata_judge(dec._G, src, dst, route)
    assert got is not None and got[0] == "unexpected", got

    def broken(g, s, d, r, sp=0, dp=0):
        raise RuntimeError("planted")
    monkeypatch.setattr(c, "_metadata_diff", broken)
    with pytest.raises(c._MetadataMismatch):
        c._metadata_check(dec._G, src, dst, route)


# ------------------------------------------------------------------- N-2
def test_N_2_the_transcoder_s_floor_is_25_db():
    tr = _load("jxl_jpeg_transcoder")
    assert tr.VERIFY_LOSSY_MIN_PSNR == 25.0
    assert "VERIFY_LOSSY_MIN_PSNR" in tr._OVERLAY_SAFETY_SETTINGS


@needs_tools
@pytest.mark.parametrize("dist,below", [("2", True), ("0.3", False)])
def test_N_2_below_the_floor_is_an_error_and_the_source_stays(tmp_path, dist, below):
    """A JXL this run wrote under the floor from its picture (25 dB; above
    distance 1, round 130, 18): ERROR, exit 1, the source kept and the JXL left
    as it is; above the floor: deleted."""
    import numpy as np
    from PIL import Image
    d = tmp_path / HOSTILE
    d.mkdir()
    px = np.random.default_rng(7).integers(0, 256, (160, 200, 3), dtype=np.uint8)
    s = d / "noise [n].png"
    Image.fromarray(px).save(s)
    rc, log = _run(d, "jxl_jpeg_transcoder.py", d, "--mode", "1", "--force-convert",
                   "--distance", dist, "--workers", "1", "--delete-source",
                   "--delete-confirm-off")
    j = d / "converted_jxl" / "noise [n].jxl"
    if below:
        # Round 126 (#1023): the JXL below the floor never takes its final
        # name; it is kept for a look as <name>_jxlphoto-error.jxl.
        assert not j.exists(), log
        j = d / "converted_jxl" / "noise [n]_jxlphoto-error.jxl"
    assert j.is_file(), log
    dec = tmp_path / "dec.png"
    import subprocess
    subprocess.run(["djxl", str(j), str(dec)], capture_output=True, check=True)
    got = np.asarray(Image.open(dec).convert("RGB")).astype(np.float64)
    psnr = 10 * np.log10(255 ** 2 / ((px.astype(np.float64) - got) ** 2).mean())
    assert (psnr < (18.0 if below else 25.0)) == below, psnr    # on the side it says
    if below:
        assert rc == 1, log
        assert s.is_file(), log
        # Round 126 (#1022): caught by the check every run makes, before the
        # delete gate.
        assert any(l.split("|")[1].strip() == "ERROR" and "the pixel check failed" in l
                   and "below the 18.0 dB floor" in l
                   for l in log.splitlines() if l.count("|") >= 2), log
    else:
        assert rc == 0, log
        assert not s.exists(), log


# ------------------------------------------------------------------- N-10
# A real Sony note (JPEG_varied's makernote_offsets: its PrintIM entry
# points 24 bytes off), as the JXL holds it and as ExifTool's copy wrote it
# into the TIFF (the entry's offset corrected, the PrintIM bytes gone).
SONY_JXL = bytes.fromhex(
    "534f4e5920445343200000000100000e07001c00000066020000"
    "5072696e74494d003031303000000200020001000000010100000000")
SONY_TIFF = bytes.fromhex(
    "534f4e5920445343200000000100000e07001c000000f2090000"
    "000000000a000301030001000000060000000f01020005000000e802")


def test_N_10_only_the_printim_block_exiftool_drops_is_that_drop():
    c = _dec()._common
    assert len(SONY_JXL) == len(SONY_TIFF) == 54
    assert c._printim_drop_only(SONY_JXL, SONY_TIFF)
    zeroed = SONY_JXL[:9] + bytes(len(SONY_JXL) - 9)      # the checker's plant
    assert not c._printim_drop_only(SONY_JXL, zeroed)
    one = bytearray(SONY_TIFF)
    one[13] ^= 1                                         # the directory's count
    assert not c._printim_drop_only(SONY_JXL, bytes(one))
    assert not c._printim_drop_only(SONY_JXL, SONY_JXL)


def test_N_10_a_zeroed_note_has_its_own_words():
    dec = _dec()
    c = dec._common
    base = "54 -> 54 bytes, the first difference at byte 9; "
    printim = [(0, "MakerNotes", 37500, "bytes",
                base + c._MN_NOTHING_READ + " the source's maker note, and its bytes in the "
                "output's differ: nothing tells a rebuild from damage")]
    zeroed = [(0, "MakerNotes", 37500, "bytes", base + c._MN_NOT_PRINTIM)]
    rep_p, bad_p = c._metadata_verdicts(dec._G, "jxl->tiff", printim)
    rep_z, bad_z = c._metadata_verdicts(dec._G, "jxl->tiff", zeroed)
    assert not bad_p and not bad_z
    assert "PrintIM" not in rep_p[0][4] and "reads nothing of" in rep_p[0][4]
    assert "differs outside the PrintIM block" in rep_z[0][4]


# ------------------------------------------------------------------- M-2
def _magick_ok():
    return shutil.which("magick") is not None


@needs_tools
@pytest.mark.skipif(not _magick_ok(), reason="needs ImageMagick")
def test_M_2_a_lossy_icc_blob_without_xmp_profile_decodes_in_its_own_profile(tmp_path):
    """The transcoder's lossy JXL of a JPEG with a table-curve profile holds
    the profile as a blob in its codestream and none in XMP: the decoder's
    basic route wrote djxl's LINEAR sRGB with djxl's profile (another colour
    space than the photo's; dev24 then refused the TIFF, dev23 deleted the
    JXL after it). Now converted to the JXL's own profile, checked, deleted."""
    import subprocess
    import numpy as np
    import tifffile
    from PIL import Image
    from test_crossfix_r116_left_out import _lut_profile
    d = tmp_path / HOSTILE
    d.mkdir()
    icc = _lut_profile()
    y, x = np.mgrid[0:96, 0:128]
    px = np.stack([x * 2 % 256, y * 2 % 256, (x + y) % 256], -1).astype(np.uint8)
    Image.fromarray(px).save(d / "blob [b] 1.jpg", "JPEG", quality=95, icc_profile=icc)
    rc, log = _run(d, "jxl_jpeg_transcoder.py", d, "--mode", "1", "--force-convert",
                   "--distance", "1", "--workers", "1")
    assert rc == 0, log
    jxl = d / "converted_jxl" / "blob [b] 1.jxl"
    probe = tmp_path / "probe"
    probe.mkdir()
    subprocess.run(["djxl", str(jxl), str(probe / "p.png"), f"--icc_out={probe / 'o.icc'}",
                    f"--orig_icc_out={probe / 'g.icc'}"], check=True, capture_output=True)
    blob = (probe / "g.icc").read_bytes()
    assert (probe / "o.icc").read_bytes() != blob, "fixture: not a lossy ICC blob"
    out = d / "tiff [t]"
    rc, log = _run(d, "jxl_tiff_decoder.py", jxl.parent, out, "--mode", "0", "--workers", "1",
                   "--no-preview", "--delete-source", "--delete-confirm-off")
    assert rc == 0, log
    assert "converted: lossy ICC blob" in log or "CONVERTED from djxl's linear sRGB" in log, log
    tif = out / "blob [b] 1.tif"
    assert tif.is_file(), log
    assert not jxl.exists(), log
    with tifffile.TiffFile(str(tif)) as tf:
        page = tf.pages[0]
        assert bytes(page.tags[34675].value) == blob
        got = page.asarray()[..., :3].astype(np.float64)
    # The TIFF's pixels are in the photo's profile: close to the JPEG's own
    # (the lossy step only), never djxl's linear numbers.
    ref = np.asarray(Image.open(d / "blob [b] 1.jpg").convert("RGB")).astype(np.float64)
    if got.max() > 255:
        got = got / 257.0
    psnr = 10 * np.log10(255.0 ** 2 / ((ref - got) ** 2).mean())
    assert psnr > 30, psnr


# ------------------------------------------------------------------- N-6
@needs_tools
def test_N_6_the_probe_says_when_the_xmp_goes_by_name(tmp_path):
    """_xmp_would_go_by_name: True for a packet ExifTool will not edit
    (a repeated property, Canon DPP), False for a plain one."""
    import subprocess
    from test_crossfix_r121_transcoder_metadata import _DUP_XMP, _plain_jpeg
    tr = _load("jxl_jpeg_transcoder")
    tr.setup_logger()
    d = tmp_path / HOSTILE
    d.mkdir()
    dup, plain = d / "dup [x] 1.jpg", d / "plain [x] 1.jpg"
    _plain_jpeg(dup, seed=12)
    _plain_jpeg(plain, seed=13)
    (d / "dup.xmp").write_bytes(_DUP_XMP)
    subprocess.run(["exiftool", "-overwrite_original", "-XMP<=dup.xmp", dup.name], cwd=d,
                   check=True, capture_output=True)
    subprocess.run(["exiftool", "-overwrite_original", "-XMP-xmp:Rating=3", plain.name], cwd=d,
                   check=True, capture_output=True)
    assert tr._xmp_would_go_by_name(dup) is True
    assert tr._xmp_would_go_by_name(plain) is False


DPP_JPEGS = ("prog422__2016EndYearParty (7).JPG", "prog444__Aniversario Itaercio 056.jpg")


@needs_tools
@pytest.mark.skipif(not all((OWNER / "JPEG_varied" / n).is_file() for n in DPP_JPEGS),
                    reason="the owner's fixtures")
def test_N_6_an_existing_output_whose_xmp_went_by_name_is_left_out(tmp_path):
    """The checker's two Canon DPP JPEGs: their existing JXLs (XMP copied by
    name) are judged by the next deleting run -- "left out", never
    "unexpected"; the JPEGs stay."""
    d = tmp_path / HOSTILE
    d.mkdir()
    for n in DPP_JPEGS:
        shutil.copy2(OWNER / "JPEG_varied" / n, d / n)
    args = ["--mode", "1", "--force-convert", "--from-jpeg", "--distance", "1", "--workers", "1"]
    rc, log = _run(d, "jxl_jpeg_transcoder.py", d, *args)
    rc, log = _run(d, "jxl_jpeg_transcoder.py", d, *args, "--delete-source", "--delete-skipped",
                   "--delete-confirm-off")
    flat = " ".join(log.split())
    for n in DPP_JPEGS:
        assert (d / n).is_file(), log
        stem = Path(n).stem
        lines = [l for l in log.splitlines() if "KEEP" in l and stem in l]
        assert lines and all("metadata left out" in l and "metadata unexpected" not in l
                             for l in lines), flat


# ------------------------------------------------------------------- M-3
def _t(typ, value, bo="<"):
    """A raw tag of `typ` holding `value` (numbers, (num, den) pairs or bytes)."""
    c = _dec()._common
    if isinstance(value, bytes):
        raw = value
    elif typ in (5, 10):
        raw = b"".join(struct.pack(bo + ("II" if typ == 5 else "ii"), n, d) for n, d in value)
    else:
        raw = struct.pack(bo + {3: "H", 4: "I", 1: "B"}[typ] * len(value), *value)
    return c._RawTag(typ, len(value), raw, 0, len(raw))


# (route, group, code, kind, source tag or None, output tag or None, passes)
# Each entry measured on real masters an older version wrote; each passing
# case has a case beside it where the SAME key changed for another reason.
_OLD_COPY_CASES = {
    "mandatory_531": ("tiff->jxl", "IFD0", 531, "added", None, (3, (1,)), True),
    "mandatory_531_other_value": ("tiff->jxl", "IFD0", 531, "added", None, (3, (2,)), False),
    "mandatory_exifversion": ("jpeg->jxl", "ExifIFD", 36864, "added", None, (7, b"0232"), True),
    "exifversion_other": ("jpeg->jxl", "ExifIFD", 36864, "added", None, (7, b"0231"), False),
    "mandatory_colorspace": ("tiff->jxl", "ExifIFD", 40961, "added", None, (3, (0xFFFF,)), True),
    "colorspace_srgb": ("tiff->jxl", "ExifIFD", 40961, "added", None, (3, (1,)), False),
    "mandatory_gps_version": ("tiff->jxl", "GPS", 0, "added", None, (1, (2, 3, 0, 0)), True),
    "mandatory_interop": ("jxl->jpeg", "Interop", 2, "added", None, (7, b"0100"), True),
    "any_other_tag_added": ("tiff->jxl", "IFD0", 305, "added", None, (2, b"x\0"), False),
    "decode_resolution_1_1": ("jxl->tiff", "IFD0", 282, "added", None, (5, ((1, 1),)), True),
    "decode_resolution_300": ("jxl->tiff", "IFD0", 282, "added", None, (5, ((300, 1),)), False),
    "resolution_1_1_not_decode": ("tiff->jxl", "IFD0", 282, "added", None, (5, ((1, 1),)), False),
    "decode_lost_531": ("jxl->tiff", "IFD0", 531, "lost", (3, (1,)), None, True),
    "encode_lost_531": ("tiff->jxl", "IFD0", 531, "lost", (3, (1,)), None, False),
    "lost_make": ("jxl->tiff", "IFD0", 271, "lost", (2, b"CAM\0"), None, False),
    "short_long": ("tiff->jxl", "ExifIFD", 40962, "changed", (4, (6000,)), (3, (6000,)), True),
    "short_long_other": ("tiff->jxl", "ExifIFD", 40962, "changed", (4, (6000,)), (3, (6001,)), False),
    "rational_reduced": ("tiff->jxl", "ExifIFD", 33434, "changed", (5, ((10, 2500),)),
                         (5, ((1, 250),)), True),
    "rational_other": ("tiff->jxl", "ExifIFD", 33434, "changed", (5, ((10, 2500),)),
                       (5, ((1, 251),)), False),
    "rational_0_0": ("jpeg->jxl", "ExifIFD", 37381, "changed", (5, ((0, 0),)),
                     (5, ((0, 1),)), False),
    "gps_minutes_as_seconds": ("jpeg->jxl", "GPS", 2, "changed",
                               (5, ((35, 1), (230895960, 10000000), (0, 1))),
                               (5, ((35, 1), (23, 1), (13262, 2467))), True),
    "gps_other_seconds": ("jpeg->jxl", "GPS", 2, "changed",
                          (5, ((35, 1), (230895960, 10000000), (0, 1))),
                          (5, ((35, 1), (23, 1), (13263, 2467))), False),
    "dms_not_gps": ("jpeg->jxl", "ExifIFD", 33434, "changed",
                    (5, ((35, 1), (230895960, 10000000), (0, 1))),
                    (5, ((35, 1), (23, 1), (13262, 2467))), False),
    "ascii_trailing": ("tiff->jxl", "IFD0", 270, "changed", (2, b"scan   \0"), (2, b"scan\0"), True),
    "ascii_other": ("tiff->jxl", "IFD0", 270, "changed", (2, b"scan\0"), (2, b"scam\0"), False),
    "gps_method_header": ("jpeg->jxl", "GPS", 27, "changed", (7, b"GPS"),
                          (7, b"ASCII\0\0\0GPS"), True),
    "gps_method_other_text": ("jpeg->jxl", "GPS", 27, "changed", (2, b"ASCII\0\0\0NETWORK\0"),
                              (7, b"ASCII\0\0\0ASCII"), False),
    "user_comment_blank": ("tiff->jxl", "ExifIFD", 37510, "changed", (7, b"\0" * 8 + b" " * 20),
                           (7, b"ASCII\0\0\0"), True),
    "user_comment_text": ("tiff->jxl", "ExifIFD", 37510, "changed", (7, b"ASCII\0\0\0hello"),
                          (7, b"ASCII\0\0\0"), False),
    "cfa_byte_order": ("tiff->jxl", "ExifIFD", 41730, "changed",
                       (7, struct.pack(">HH", 2, 2) + b"\0\1\1\2"),
                       (7, struct.pack("<HH", 2, 2) + b"\0\1\1\2"), True),
    "cfa_other_pattern": ("tiff->jxl", "ExifIFD", 41730, "changed",
                          (7, struct.pack(">HH", 2, 2) + b"\0\1\1\2"),
                          (7, struct.pack("<HH", 2, 2) + b"\1\0\2\1"), False),
}


@pytest.mark.parametrize("case", list(_OLD_COPY_CASES))
def test_M_3_what_an_older_copy_did_without_changing_a_value(case):
    route, group, code, kind, a, b, want = _OLD_COPY_CASES[case]
    c = _dec()._common
    ta = _t(*a) if a else None
    tb = _t(*b) if b else None
    assert c._old_copy_same_value(route, group, code, kind, ta, "<", tb, "<") is want


def test_M_3_versions_in_order():
    c = _dec()._common
    k = c._toolkit_version_key
    assert k("2.22.0_beta1") < k("2.30.1-rc2") < k("2.31.0") < k("2.31.1-dev19") \
        < k("2.31.1-dev22") < k("2.31.1") < k("v2.32.0")
    assert k("2.31.1-dev3") < k("2.31.1-dev19")
    # Round 131: the first test release named -betaN.
    assert k("2.31.9") < k("2.99.0") < k("3.0.0-dev1") < k("3.0.0-beta1") < k("3.0.0-beta2") \
        < k("3.0.0-beta10") < k("3.0.0-rc1") < k("3.0.0")
    assert k("3.0.0-beta") is None and k("3.0.0beta1") is None
    assert k("unknown") is None and k("") is None and k(None) is None


@needs_tools
@pytest.mark.parametrize("version, extra, verdict",
                         [("2.31.0", False, None), ("current", False, "unexpected"),
                          (None, False, "unexpected"), ("2.31.0", True, "unexpected")],
                         ids=["old", "current", "no_history", "old_and_a_value_changed"])
def test_M_3_an_old_master_s_exiftool_copy_passes_only_there(tmp_path, monkeypatch, version,
                                                             extra, verdict):
    """A master whose EXIF ExifTool wrote the old way (a fresh EXIF block
    in the TIFF's byte order: the mandatory 531, ExifVersion,
    ComponentsConfiguration, ColorSpace added) is the TIFF's archive when an
    older version wrote it -- judged by its xmpMM:History -- and never when
    this version did, nor when a value changed beside it."""
    import subprocess
    import numpy as np
    import tifffile
    d = tmp_path / HOSTILE
    d.mkdir()
    tif = d / "DSC_0001 (2).tif"
    tifffile.imwrite(str(tif), (np.random.default_rng(1).random((48, 64, 3)) * 65535)
                     .astype(np.uint16), photometric="rgb")
    plain = tmp_path / "p.tif"
    shutil.copy2(tif, plain)
    subprocess.run(["exiftool", "-overwrite_original", "-api", "NoMandatory=1", "-Make=TESTCAM",
                    "-ExposureTime=1/250", "-FNumber=2.8", str(plain)], check=True,
                   capture_output=True)
    shutil.copy2(plain, tif)
    rc, log = _run(d, "jxl_tiff_encoder.py", d, "--mode", "0", "--distance", "0",
                   "--workers", "1")
    assert rc == 0, log
    jxl = d / "DSC_0001 (2).jxl"
    pj = tmp_path / "p.jxl"
    shutil.copy2(jxl, pj)
    subprocess.run(["exiftool", "-overwrite_original", "-exif:all=", str(pj)], check=True,
                   capture_output=True)
    subprocess.run(["exiftool", "-overwrite_original", "-ExifByteOrder=II", "-tagsfromfile",
                    str(plain), "-exif:all#"] + (["-FNumber=4"] if extra else []) + [str(pj)],
                   check=True, capture_output=True)
    shutil.copy2(pj, jxl)
    enc = _load("jxl_tiff_encoder")
    enc.setup_logger()
    c = enc._common
    ver = enc.TOOLKIT_VERSION if version == "current" else version
    monkeypatch.setattr(c, "_output_writer_version", lambda g, p: ver)
    got = c._metadata_judge(enc._G, tif, jxl, "tiff->jxl")
    if verdict is None:
        assert got is None, got
    else:
        assert got and got[0] == verdict, got
        assert ("FNumber" in got[1] or "33437" in got[1]) if extra else "531" in got[1], got
