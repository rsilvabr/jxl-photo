"""#639 (S5): a lossy JPEG -> JXL (--force-convert --from-jpeg, d > 0) of a JPEG
whose EXIF is malformed.

cjxl copies the JPEG's EXIF into the container as a block; when that block is
malformed (a broken IFD1, maker notes exiftool cannot parse) exiftool refuses
every LATER write to the JXL. Up to 2.31.1-dev21 the toolkit's own writes came
after that copy: a broken IFD1 was retried (cjxl again with `-x strip=exif`,
the EXIF then copied tag by tag), and maker notes exiftool cannot parse were an
error naming `--force-transcode`.

Round 121 (v2.31.1-dev22): cjxl's copy is taken out of the new file first, the
XMP and the markers are written, and the JPEG's EXIF block goes in LAST, as
stored, in the same command as the markers (_copy_metadata, _ExifPlan). So a
broken IFD1, a rotated JPEG with one, a Nokia's and an HTC's maker notes all
convert, byte for byte, with one encode; the retry is gone. A block that does
not reach the file as written is still the file's error (METADATA PARTIAL),
and nothing is deleted then.

Fixtures are synthetic (no dependence on E:\\TESTE) in a hostile folder:
Japanese, `[ ]`, a space, `%` and parentheses. REAL cjxl and exiftool.
"""
import hashlib
import importlib.util
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)

HOSTILE = "写真 [S5] 100%off (2)"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")

OWNER_FILES = Path(r"E:\TESTE\JPEG_varied")
OWNER_BAD_IFD1 = OWNER_FILES / "bad_ifd1__0005 (2).jpg"
OWNER_NOKIA = OWNER_FILES / "unrecognized_makernotes__06012006006.jpg"


# ----------------------------------------------------------------- helpers
def _run(tmp_path, *args, timeout=600):
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"),
           "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
           "JXLPHOTO_NO_UPDATE_CHECK": "1"}
    r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_jpeg_transcoder.py"),
                        *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, env=env,
                       stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _lossy(tmp_path, folder, *extra):
    return _run(tmp_path, folder, "--mode", "1", "--force-convert", "--from-jpeg",
                "--distance", "1", *extra)


def _folder(tmp_path, name="shoot"):
    d = tmp_path / HOSTILE / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def _plain_jpeg(path, seed=1, w=160, h=120):
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    Image.fromarray((rng.random((h, w, 3)) * 255).astype(np.uint8)).save(path, quality=90)
    return path


def _jpeg_with_exif(path, exif):
    _plain_jpeg(path)
    data = path.read_bytes()
    seg = b"Exif\x00\x00" + exif
    path.write_bytes(data[:2] + b"\xff\xe1" + struct.pack(">H", len(seg) + 2) + seg + data[2:])
    return path


def _malformed_exif():
    """IFD1 with a BitsPerSample pointing past the end of the block (what an
    HDR program wrote into one of the owner's JPEGs)."""
    make = b"TESTCAM\x00"
    ifd0_off = 8
    ifd1_off = ifd0_off + 2 + 12 + 4
    make_off = ifd1_off + 2 + 12 + 4
    ifd0 = (struct.pack("<H", 1) + struct.pack("<HHII", 0x010F, 2, len(make), make_off)
            + struct.pack("<I", ifd1_off))
    ifd1 = (struct.pack("<H", 1) + struct.pack("<HHII", 0x0102, 3, 3, 0x00FFFF00)
            + struct.pack("<I", 0))
    return b"II*\x00" + struct.pack("<I", ifd0_off) + ifd0 + ifd1 + make


def _malformed_exif_rotated(orientation=6):
    """The same broken IFD1, in a JPEG that also says Orientation = 6."""
    make = b"TESTCAM\x00"
    ifd0_off = 8
    ifd1_off = ifd0_off + 2 + 2 * 12 + 4
    make_off = ifd1_off + 2 + 12 + 4
    ifd0 = (struct.pack("<H", 2)
            + struct.pack("<HHII", 0x010F, 2, len(make), make_off)
            + struct.pack("<HHII", 0x0112, 3, 1, orientation)
            + struct.pack("<I", ifd1_off))
    ifd1 = (struct.pack("<H", 1) + struct.pack("<HHII", 0x0102, 3, 3, 0x00FFFF00)
            + struct.pack("<I", 0))
    return b"II*\x00" + struct.pack("<I", ifd0_off) + ifd0 + ifd1 + make


def _nokia_exif():
    """Make = Nokia and 64 bytes exiftool does not recognise as maker notes."""
    make = b"Nokia\x00"
    note = bytes(range(1, 65))
    ifd0_off = 8
    exif_off = ifd0_off + 2 + 2 * 12 + 4
    make_off = exif_off + 2 + 12 + 4
    note_off = make_off + len(make)
    ifd0 = (struct.pack("<H", 2)
            + struct.pack("<HHII", 0x010F, 2, len(make), make_off)
            + struct.pack("<HHII", 0x8769, 4, 1, exif_off)
            + struct.pack("<I", 0))
    exif = (struct.pack("<H", 1) + struct.pack("<HHII", 0x927C, 7, len(note), note_off)
            + struct.pack("<I", 0))
    return b"II*\x00" + struct.pack("<I", ifd0_off) + ifd0 + exif + make + note


def _htc_exif():
    """Make = HTC and the start of an HTC Desire 626's maker notes (a JPEG that
    went through WhatsApp, found on the owner's disk on 2026-11-11): exiftool
    finds an IFD in them whose entries point far outside the block and says
    `[minor] Bad MakerNotes offset for Unknown_0x0000` on every write."""
    make = b"HTC\x00"
    note = (b"cameraid_I\x00\x00\x00\x00"
            + bytes.fromhex("0400" "0000" "0100" "00000100" "00001000"
                            "0000" "0400" "00000100" "00000d00")
            + bytes(64))
    ifd0_off = 8
    exif_off = ifd0_off + 2 + 2 * 12 + 4
    make_off = exif_off + 2 + 12 + 4
    note_off = make_off + len(make)
    ifd0 = (struct.pack("<H", 2)
            + struct.pack("<HHII", 0x010F, 2, len(make), make_off)
            + struct.pack("<HHII", 0x8769, 4, 1, exif_off)
            + struct.pack("<I", 0))
    exif = (struct.pack("<H", 1) + struct.pack("<HHII", 0x927C, 7, len(note), note_off)
            + struct.pack("<I", 0))
    return b"II*\x00" + struct.pack("<I", ifd0_off) + ifd0 + exif + make + note


def _healthy_jpeg(path):
    _plain_jpeg(path)
    r = subprocess.run(["exiftool", "-overwrite_original", "-Make=Nikon", "-Model=Z 7",
                        "-ISO=100", path.name], cwd=str(path.parent),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    return path


def _tags(path, *names):
    path = Path(path)
    r = subprocess.run(["exiftool", "-j", "-n", "-G1", *[f"-{n}" for n in names], path.name],
                       cwd=str(path.parent), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return json.loads(r.stdout)[0] if r.stdout.strip() else {}


def _relation(path):
    rel = _tags(path, "XMP-dc:Relation").get("XMP-dc:Relation", [])
    return [rel] if isinstance(rel, str) else list(rel)


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _jxls(folder):
    return sorted(p for p in Path(folder).rglob("*.jxl"))


def _leftovers(folder):
    return [p for p in Path(folder).rglob("*.tmp")]


_MODS = {}


def _tr():
    if "tr" not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(
                "s5_lossy_transcoder", str(SCRIPTS / "jxl_jpeg_transcoder.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS["tr"] = mod
    return _MODS["tr"]


def _encode(m, src, distance=1.0):
    out = src.parent / "converted_jxl"
    out.mkdir(exist_ok=True)
    final = out / (src.stem + ".jxl")
    return m.encode_to_jxl(src, final, final, 7, distance, False, False), final


# ------------------------------------------------------------------- tests
def _exif_block(path):
    """The EXIF block of a JPEG (APP1) or a JXL (Exif box) as stored."""
    m = _tr()
    kind = "jpeg" if Path(path).read_bytes()[:2] == b"\xff\xd8" else "jxl"
    return m._common._exif_blob_of(m._G, str(path), kind)


def _cjxl_encodes(cmds):
    # Round 114: the damage check's cjxl (--lossless_jpeg=1) is not an encode.
    return [c for c in cmds if c and "cjxl" in str(c[0]) and "--lossless_jpeg=1" not in c]


@needs_tools
def test_639_a_broken_ifd1_converts_with_its_exif_and_markers(tmp_path):
    jpg = _jpeg_with_exif(_folder(tmp_path, "ifd1") / "DSC_0001 (2).jpg", _malformed_exif())
    before = _sha(jpg)
    rc, out = _lossy(tmp_path, jpg.parent)
    flat = " ".join(out.split())
    assert rc == 0, out
    assert "ERROR" not in out, out
    assert "metadata copied again" not in flat, out          # round 121: no retry
    jxl = _jxls(jpg.parent)
    assert len(jxl) == 1, jxl
    assert _exif_block(jxl[0]) == _malformed_exif()           # as stored
    rel = " ".join(_relation(jxl[0]))
    assert "jxlphoto-src:" in rel and "jxlphoto-srcsum:" in rel, rel
    assert "jxlphoto-origin:jpeg" in rel, rel
    assert _sha(jpg) == before and jpg.exists()
    assert not _leftovers(jpg.parent)


@needs_tools
def test_639_a_rotated_jpeg_with_a_broken_ifd1_converts_and_stays_rotated(tmp_path):
    """dev21 refused it (its retry, `-x strip=exif`, would have dropped the
    codestream orientation). Round 121 encodes once: the codestream keeps the
    orientation cjxl read, the Exif box is the JPEG's block as stored."""
    m = _tr()
    jpg = _jpeg_with_exif(_folder(tmp_path, "rot") / "DSC_0001 (2).jpg",
                          _malformed_exif_rotated(6))
    rc, out = _lossy(tmp_path, jpg.parent)
    assert rc == 0, out
    jxl = _jxls(jpg.parent)
    assert len(jxl) == 1, out
    assert m._header_orientation(jxl[0]) == 6
    assert _exif_block(jxl[0]) == _malformed_exif_rotated(6)
    assert not _leftovers(jpg.parent)


@needs_tools
def test_639_one_encode_and_no_tag_copy_for_a_broken_ifd1(tmp_path, monkeypatch):
    """No second cjxl, no `-x strip=exif`, and the EXIF is not copied tag by
    tag (the old copy's _verify_exif_kept never runs)."""
    m = _tr()
    m.setup_logger()
    jpg = _jpeg_with_exif(_folder(tmp_path, "once_enc") / "DSC_0001 (2).jpg",
                          _malformed_exif())
    cmds, kept = [], []
    real_run = m._run_captured
    monkeypatch.setattr(m, "_run_captured",
                        lambda cmd, *a, **k: (cmds.append(list(cmd)), real_run(cmd, *a, **k))[1])
    monkeypatch.setattr(m, "_verify_exif_kept", lambda *a, **k: kept.append(a))
    res, final = _encode(m, jpg)
    assert res[1] == "ok", res
    assert len(_cjxl_encodes(cmds)) == 1, cmds
    assert not any("strip=exif" in c for cmd in cmds for c in cmd)
    assert not kept
    assert _exif_block(final) == _malformed_exif()


@needs_tools
def test_639_nothing_is_written_twice_in_the_output(tmp_path):
    """The markers appear once each (no #531-style doubling)."""
    jpg = _jpeg_with_exif(_folder(tmp_path, "once") / "DSC_0001 (2).jpg", _malformed_exif())
    rc, out = _lossy(tmp_path, jpg.parent)
    assert rc == 0, out
    rel = _relation(_jxls(jpg.parent)[0])
    assert len(rel) == len(set(rel)), rel
    assert len([t for t in rel if t.startswith("jxlphoto-srcsum:")]) == 1, rel


@needs_tools
def test_639_broken_ifd1_with_delete_source_deletes_after_a_complete_output(tmp_path):
    """--delete-source: the JPEG goes only because the output is a complete
    JXL with its EXIF as stored; the JXL stays."""
    jpg = _jpeg_with_exif(_folder(tmp_path, "del") / "DSC_0001 (2).jpg", _malformed_exif())
    rc, out = _lossy(tmp_path, jpg.parent, "--delete-source", "--delete-confirm-off")
    jxl = _jxls(jpg.parent)
    assert rc == 0, out
    assert len(jxl) == 1, out
    assert _exif_block(jxl[0]) == _malformed_exif(), out
    assert not jpg.exists(), out       # the output is complete, EXIF included
    assert not _leftovers(jpg.parent)


@needs_tools
@pytest.mark.parametrize("make", ["nokia", "htc"])
def test_639_maker_notes_exiftool_cannot_parse_convert_as_stored(tmp_path, make):
    """dev21: an error naming --force-transcode (ExifTool refused every write
    after cjxl's copy). Round 121: the block goes in last, byte for byte, the
    markers with it."""
    exif = _nokia_exif() if make == "nokia" else _htc_exif()
    jpg = _jpeg_with_exif(_folder(tmp_path, make) / "DSC_0001 (2).jpg", exif)
    before = _sha(jpg)
    rc, out = _lossy(tmp_path, jpg.parent)
    assert rc == 0, out
    jxl = _jxls(jpg.parent)
    assert len(jxl) == 1, out
    assert _exif_block(jxl[0]) == exif
    assert any(t.startswith("jxlphoto-srcsum:") for t in _relation(jxl[0]))
    assert not _leftovers(jpg.parent)
    assert _sha(jpg) == before and jpg.exists()


@pytest.mark.parametrize("wording", [
    "Error: [minor] Maker notes could not be parsed - x.jxl.tmp",
    "Error: [minor] Bad MakerNotes offset for Unknown_0x0000 - x.jxl.tmp",
    "Warning: [minor] Overlapping MakerNotes values - x.jxl.tmp",
])
def test_639_the_hint_covers_every_maker_note_wording(wording):
    m = _tr()
    msg = m._with_makernote_hint("provenance/history write failed (exiftool rc=1): " + wording)
    assert msg.startswith("provenance/history write failed") and wording in msg
    assert "--force-transcode" in msg


def test_639_the_hint_stays_off_other_failures():
    m = _tr()
    msg = "provenance/history write failed (exiftool rc=1): Error: File not found - x.jxl.tmp"
    assert m._with_makernote_hint(msg) == msg


@needs_tools
def test_639_the_way_out_works_the_lossless_transcode_of_the_same_file(tmp_path):
    jpg = _jpeg_with_exif(_folder(tmp_path, "nokia_ll") / "DSC_0001 (2).jpg", _nokia_exif())
    rc, out = _run(tmp_path, jpg.parent, "--mode", "1", "--force-transcode")
    assert rc == 0, out
    assert len(_jxls(jpg.parent)) == 1, out


@needs_tools
def test_639_a_healthy_jpeg_is_encoded_once_with_its_block(tmp_path, monkeypatch):
    jpg = _healthy_jpeg(_folder(tmp_path, "ok") / "DSC_0001 (2).jpg")
    m = _tr()
    m.setup_logger()
    calls = []
    real = m._verify_exif_kept
    monkeypatch.setattr(m, "_verify_exif_kept",
                        lambda *a, **k: (calls.append(a), real(*a, **k))[1])
    cjxl_cmds = []
    real_run = m._run_captured
    monkeypatch.setattr(m, "_run_captured",
                        lambda cmd, *a, **k: (cjxl_cmds.append(list(cmd)), real_run(cmd, *a, **k))[1])
    res, final = _encode(m, jpg)
    assert res[1] == "ok", res
    assert not calls, calls
    assert len(_cjxl_encodes(cjxl_cmds)) == 1, cjxl_cmds
    assert not any("strip=exif" in c for cmd in cjxl_cmds for c in cmd)
    assert _tags(final, "IFD0:Make").get("IFD0:Make") == "Nikon"
    assert _exif_block(final) == _exif_block(jpg)


@needs_tools
def test_639_a_block_that_does_not_land_as_written_is_an_error_and_removed(tmp_path, monkeypatch):
    """Fail closed: the block read back from the output must be the one
    written (METADATA PARTIAL otherwise); the file is an error, the partial
    output is gone and the source stays -- --delete-source never acts on it."""
    jpg = _jpeg_with_exif(_folder(tmp_path, "lost") / "DSC_0001 (2).jpg", _malformed_exif())
    before = _sha(jpg)
    m = _tr()
    m.setup_logger()
    real = m._common._exif_blob_of

    def other_block(g, path, kind):
        blob = real(g, path, kind)
        return blob[:-1] + b"\x01" if blob and kind == "jxl" else blob

    monkeypatch.setattr(m._common, "_exif_blob_of", other_block)
    res, final = _encode(m, jpg)
    assert res[1] == "error", res
    assert "METADATA PARTIAL" in res[2], res
    assert not final.exists()
    assert not _leftovers(jpg.parent)
    assert _sha(jpg) == before


@needs_tools
def test_639_a_tag_copy_that_lost_the_exif_is_an_error_and_removed(tmp_path, monkeypatch):
    """The fallback (a block that cannot be read as stored: the EXIF copied
    tag by tag) still checks that EXIF arrived (_verify_exif_kept)."""
    jpg = _jpeg_with_exif(_folder(tmp_path, "lost_tags") / "DSC_0001 (2).jpg",
                          _malformed_exif())
    before = _sha(jpg)
    m = _tr()
    m.setup_logger()
    monkeypatch.setattr(m, "_source_exif_blob", lambda p, k: (None, "simulated"))
    real = m._exif_tag_count
    monkeypatch.setattr(m, "_exif_tag_count",
                        lambda p: 0 if Path(p).suffix == ".tmp" or ".jxl" in Path(p).name
                        else real(p))
    res, final = _encode(m, jpg)
    assert res[1] == "error", res
    assert "METADATA PARTIAL" in res[2], res
    assert not final.exists()
    assert not _leftovers(jpg.parent)
    assert _sha(jpg) == before


@needs_tools
def test_639_a_failing_copy_is_the_file_s_error_once(tmp_path, monkeypatch):
    jpg = _jpeg_with_exif(_folder(tmp_path, "twice") / "DSC_0001 (2).jpg", _malformed_exif())
    m = _tr()
    m.setup_logger()
    calls = []

    def failing(src, dst, *a, **k):
        calls.append(Path(dst).name)
        raise RuntimeError("metadata copy failed (exiftool rc=1): simulated")

    monkeypatch.setattr(m, "_copy_metadata", failing)
    res, final = _encode(m, jpg)
    assert res[1] == "error" and "simulated" in res[2], res
    assert len(calls) == 1, calls
    assert not final.exists() and not _leftovers(jpg.parent)


@needs_tools
def test_639_a_png_input_whose_copy_fails_is_an_error(tmp_path, monkeypatch):
    folder = _folder(tmp_path, "png")
    png = folder / "DSC_0001 (2).png"
    Image.fromarray((np.random.default_rng(3).random((60, 80, 3)) * 255).astype(np.uint8)).save(png)
    m = _tr()
    m.setup_logger()
    calls = []

    def failing(src, dst, *a, **k):
        calls.append(1)
        raise RuntimeError("metadata copy failed (exiftool rc=1): simulated")

    monkeypatch.setattr(m, "_copy_metadata", failing)
    res, final = _encode(m, png)
    assert res[1] == "error" and len(calls) == 1, (res, calls)


# ------------------------------------------------- the owner's two real files
@needs_tools
@pytest.mark.skipif(not OWNER_BAD_IFD1.exists(), reason="E:\\TESTE\\JPEG_varied not present")
def test_639_owner_file_with_a_broken_ifd1(tmp_path):
    folder = _folder(tmp_path, "owner1")
    jpg = folder / OWNER_BAD_IFD1.name
    shutil.copy2(OWNER_BAD_IFD1, jpg)
    rc, out = _lossy(tmp_path, folder)
    assert rc == 0, out
    jxl = _jxls(folder)
    assert len(jxl) == 1, out
    assert _exif_block(jxl[0]) == _exif_block(jpg), out
    assert any(t.startswith("jxlphoto-srcsum:") for t in _relation(jxl[0]))


@needs_tools
@pytest.mark.skipif(not OWNER_NOKIA.exists(), reason="E:\\TESTE\\JPEG_varied not present")
def test_639_owner_nokia_file_converts_with_its_block(tmp_path):
    """dev21: an error naming --force-transcode. Round 121: converted, the
    EXIF as stored (its maker notes included); with --delete-source the JPEG
    goes only after the delete gate's own checks."""
    folder = _folder(tmp_path, "owner2")
    jpg = folder / OWNER_NOKIA.name
    shutil.copy2(OWNER_NOKIA, jpg)
    want = _exif_block(jpg)
    rc, out = _lossy(tmp_path, folder)
    assert rc == 0, out
    jxl = _jxls(folder)
    assert len(jxl) == 1, out
    assert _exif_block(jxl[0]) == want, out
