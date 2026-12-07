"""Round 115 of the cross-review fixes (U-04, decision D-1): the master's
integrity record, jxlphoto-codesum.

A lossless JXL has no checksum of its own, and djxl decodes most changed bits
with exit 0 and other pixels. Every JXL the toolkit encodes from pixels now
names its codestream in dc:Relation; a JXL whose record names other picture
data (or cannot be checked) is never decoded, replaced in place or taken as
proof; one without a record is used as before and counted. Also the checker's
R-1 of round 114 (the sBIT tolerance) and its 4:1:1 sentence.

Real cjxl, djxl and exiftool; every path a run touches is inside a folder with
Japanese, brackets, a space and '%'.

Pre-fix proof: copy this file and conftest.py next to the scripts of the
commit before (git show d29e974:<file>) and run it there.
"""
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import jxl_jpeg_transcoder as tr  # noqa: E402
import jxl_photo_common as common  # noqa: E402

_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason="needs cjxl, djxl and exiftool on PATH")

# Japanese (azumayama), brackets, a space and '%' (AGENTS.md, Verification).
HOSTILE = "\u543e\u59bb\u5c71 [FINAL] 100%off %d"
CHANGED = ("its picture data does not match its integrity record "
           "(changed or damaged since, or the record is)")
SUMMARY = "carry no integrity record"


# ------------------------------------------------------------------ helpers

def _env(tmp_path):
    return {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"),
            "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
            "JXLPHOTO_NO_UPDATE_CHECK": "1", "APPDATA": str(tmp_path / "appdata"),
            "PYTHONIOENCODING": "utf-8"}


def _run(tmp_path, script, *args):
    r = subprocess.run([sys.executable, str(REPO / script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=900, env=_env(tmp_path), stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _marks(path: Path) -> list:
    """The codesum tokens a file carries in its dc:Relation, read by ExifTool
    (a JPEG archive keeps its XMP Brotli-compressed: the bytes do not show
    it)."""
    _creator, tokens = tr._read_creator_and_relation(Path(path))
    return [t for t in tokens if str(t).startswith(common.CODESUM_PREFIX)]


def _own(path: Path) -> str:
    tok = common._codesum_token(path)
    assert tok, path
    return tok


def _picture(seed=1, h=96, w=128):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.stack([(xx * 200 + yy * 3) % 60000, (yy * 250) % 60000,
                    ((xx + yy) * 100) % 60000], -1)
    return (img + rng.integers(0, 50, img.shape)).astype(np.uint16)


def _tiff(path: Path, seed=1, hw=(96, 128)):
    import tifffile
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(str(path), _picture(seed, *hw), photometric="rgb")
    return path


def _encode(tmp_path, src_dir, out_dir, *extra):
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", src_dir, out_dir, "--mode", "0",
                   "--distance", "0", "--effort", "1", "--workers", "1", *extra)
    assert rc == 0, log[-3000:]
    return log


def _master(tmp_path, name="DSC_0001 (2)", hw=(96, 128), extra=()):
    """A lossless master of the encoder, in a hostile folder: (tif, jxl)."""
    base = tmp_path / HOSTILE
    tif = _tiff(base / "tif [src]" / f"{name}.tif", hw=hw)
    jdir = base / "jxl [\u4e00\u6642]"
    _encode(tmp_path, tif.parent, jdir, *extra)
    jxl = jdir / f"{name}.jxl"
    assert jxl.exists()
    return tif, jxl


def _decode_png(jxl: Path, work: Path):
    import imagecodecs
    out = work / "check.png"
    if out.exists():
        out.unlink()
    r = subprocess.run(["djxl", str(jxl), str(out), "--bits_per_sample=16"],
                       capture_output=True)
    if r.returncode != 0 or not out.exists():
        return None
    return imagecodecs.png_decode(out.read_bytes())


def _flip_accepted(jxl: Path, work: Path) -> bytes:
    """The bytes of `jxl` with ONE bit flipped in its codestream that djxl
    still decodes with exit 0, to other pixels (U-04's case)."""
    work.mkdir(parents=True, exist_ok=True)
    data = jxl.read_bytes()
    with open(jxl, "rb") as f:
        end = f.seek(0, 2)
        boxes = common._jxl_boxes(f, end)
    cs = [b for b in boxes if b[0] in (b"jxlc", b"jxlp")]
    typ, pos, hdr, size = cs[-1]
    lo = pos + hdr + (4 if typ == b"jxlp" else 0)
    hi = pos + size
    shutil.copy2(jxl, work / "sound.jxl")
    ref = _decode_png(work / "sound.jxl", work)
    assert ref is not None
    for k in range(160):
        p = lo + (hi - lo) * (k + 1) // 162
        d = bytearray(data)
        d[p] ^= 1 << (k % 8)
        (work / "flip.jxl").write_bytes(bytes(d))
        got = _decode_png(work / "flip.jxl", work)
        if got is not None and got.shape == ref.shape and not np.array_equal(got, ref):
            return bytes(d)
    pytest.fail("no bit flip that djxl decodes with exit 0 to other pixels")


def _flip(jxl: Path, work: Path) -> bytes:
    """Flip one accepted bit of `jxl` in place, its modified date and size
    kept (checker N-1: bit rot changes neither). Returns the new bytes."""
    st = jxl.stat()
    data = _flip_accepted(jxl, work)
    jxl.write_bytes(data)
    os.utime(jxl, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert jxl.stat().st_mtime_ns == st.st_mtime_ns and jxl.stat().st_size == st.st_size
    return data


def _strip_record(jxl: Path):
    """A master as every version before 2.31.1 wrote it: no codesum."""
    tok = _marks(jxl)
    assert tok
    r = tr._run_exiftool_argfile(["-overwrite_original",
                                  *[f"-XMP-dc:Relation-={t}" for t in tok], str(jxl)])
    assert r.returncode == 0 and not _marks(jxl)


# ----------------------------------------------------------- the record itself

@needs_tools
def test_the_encoder_writes_exactly_its_own_record(tmp_path):
    _tif, jxl = _master(tmp_path)
    assert _marks(jxl) == [_own(jxl)]
    assert tr._codesum_problem(jxl) == ("ok", "")


@needs_tools
def test_the_record_with_an_explorer_thumbnail_and_a_lossy_master(tmp_path):
    base = tmp_path / HOSTILE
    tif = _tiff(base / "src" / "a (1).tif")
    out = base / "lossy"
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", tif.parent, out, "--mode", "0",
                   "--distance", "1", "--effort", "3", "--workers", "1",
                   "--explorer-thumbnail", "on")
    assert rc == 0, log[-3000:]
    jxl = out / "a (1).jxl"
    assert _marks(jxl) == [_own(jxl)]


@needs_tools
def test_metadata_edits_and_box_order_do_not_change_the_record(tmp_path):
    _tif, jxl = _master(tmp_path)
    tok = _own(jxl)
    r = tr._run_exiftool_argfile(["-overwrite_original", "-XMP-dc:Title=hello",
                                  "-Artist=me", "-XMP-dc:Description=a caption", str(jxl)])
    assert r.returncode == 0
    assert _own(jxl) == tok and _marks(jxl) == [tok]
    common.reorder_jxl_boxes(jxl)
    assert _own(jxl) == tok
    assert tr._codesum_problem(jxl)[0] == "ok"


def _boxes(data: bytes):
    out, i = [], 0
    while i < len(data):
        size, typ = struct.unpack(">I4s", data[i:i + 8])
        out.append((typ, data[i + 8:i + size]))
        i += size
    return out


def _box(typ: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", 8 + len(payload)) + typ + payload


@needs_tools
def test_bare_jxlc_and_jxlp_parts_name_the_same_codestream(tmp_path):
    """The value is the codestream's: a bare file, its jxlc container and the
    same codestream cut into three jxlp parts (with their index) agree."""
    import imagecodecs
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    png = tmp_path / "a.png"
    png.write_bytes(imagecodecs.png_encode(_picture(3, 40, 50)))
    made = tmp_path / "made.jxl"
    subprocess.run(["cjxl", str(png), str(made), "-d", "0"], check=True,
                   capture_output=True)
    data = made.read_bytes()
    if data[:2] == b"\xff\x0a":
        cs = data
    else:
        cs = b"".join(p[4:] if t == b"jxlp" else p
                      for t, p in _boxes(data) if t in (b"jxlc", b"jxlp"))
    assert cs[:2] == b"\xff\x0a"
    bare = d / "bare.jxl"
    bare.write_bytes(cs)
    sig = bytes.fromhex("0000000c4a584c200d0a870a")
    ftyp = _box(b"ftyp", b"jxl \x00\x00\x00\x00jxl ")
    jxlc = d / "jxlc.jxl"
    jxlc.write_bytes(sig + ftyp + _box(b"jxlc", cs))
    n = len(cs)
    parts = [cs[:n // 3], cs[n // 3:2 * n // 3], cs[2 * n // 3:]]
    jxlp = d / "jxlp.jxl"
    jxlp.write_bytes(sig + ftyp + b"".join(
        _box(b"jxlp", struct.pack(">I", i | (0x80000000 if i == 2 else 0)) + p)
        for i, p in enumerate(parts)))
    toks = {common._codesum_token(p) for p in (bare, jxlc, jxlp)}
    assert len(toks) == 1 and None not in toks
    # djxl reads the three as the same picture: the cut is a valid file.
    a = _decode_png(bare, tmp_path)
    b = _decode_png(jxlp, tmp_path)
    assert a is not None and b is not None and np.array_equal(a, b)
    tok = toks.pop()
    for p in (bare, jxlc, jxlp):
        assert tr._codesum_problem(p, [tok]) == ("ok", "")
    # A jxlp sequence with a part missing is "unread", never "none" or "ok".
    cut = d / "cut.jxl"
    cut.write_bytes(sig + ftyp + b"".join(
        _box(b"jxlp", struct.pack(">I", i | (0x80000000 if i == 2 else 0)) + p)
        for i, p in enumerate(parts) if i != 1))
    assert tr._codesum_problem(cut, [tok])[0] == "unread"


@needs_tools
def test_the_four_states(tmp_path, monkeypatch):
    _tif, jxl = _master(tmp_path)
    tok = _own(jxl)
    other = common.CODESUM_PREFIX + "0" * 32
    assert tr._codesum_problem(jxl, [tok]) == ("ok", "")
    assert tr._codesum_problem(jxl, ["jxlphoto-src:abc"])[0] == "none"
    assert tr._codesum_problem(jxl, [other]) == ("bad", CHANGED)
    assert tr._codesum_problem(jxl, [tok, other])[0] == "bad"          # two records
    assert tr._codesum_problem(jxl, [tok.upper().replace("JXLPHOTO-CODESUM:",
                                                         common.CODESUM_PREFIX)])[0] == "bad"
    assert tr._codesum_problem(jxl, [tok[:-1]])[0] == "bad"            # malformed
    assert tr._codesum_refusal(jxl, [tok]) is None
    assert tr._codesum_refusal(jxl, []) is None                         # D-1b: as before
    assert tr._codesum_refusal(jxl, [other]) == CHANGED
    # The file read whole but its metadata not: "unread", never "none".
    def boom(*a, **k):
        raise RuntimeError("exiftool could not read it")
    monkeypatch.setattr(tr, "_read_creator_and_relation", boom)
    state, why = tr._codesum_problem(jxl)
    assert state == "unread" and "could not be checked" in why
    assert tr._codesum_refusal(jxl)
    monkeypatch.undo()
    # The codestream cannot be read (locked, cut, gone): "unread" too.
    monkeypatch.setattr(common, "_codestream_digest", lambda p: None)
    state, why = tr._codesum_problem(jxl, [tok])
    assert state == "unread" and "could not be checked" in why
    monkeypatch.undo()
    # A flipped bit in the codestream: "bad".
    _flip(jxl, tmp_path / "w")
    assert tr._codesum_problem(jxl)[0] == "bad"


@needs_tools
def test_own_record_check_of_a_writer(tmp_path):
    _tif, jxl = _master(tmp_path)
    assert tr._own_codesum_problem(jxl) is None
    _strip_record(jxl)
    assert "does not carry its integrity record" in tr._own_codesum_problem(jxl)


@needs_tools
def test_a_jpeg_archive_never_fails_on_a_record_its_jpeg_carries(tmp_path):
    """A jbrd archive holds the JPEG's XMP byte for byte: a token there (a
    JPEG whose XMP came from a master) is not this codestream's record."""
    import imagecodecs
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    jpg = tmp_path / "a.jpg"
    jpg.write_bytes(imagecodecs.jpeg8_encode((_picture(5, 40, 48) >> 8).astype(np.uint8),
                                             level=90))
    r = subprocess.run(["exiftool", "-q", "-overwrite_original",
                        "-XMP-dc:Relation+=" + common.CODESUM_PREFIX + "1" * 32, str(jpg)],
                       capture_output=True)
    assert r.returncode == 0
    arc = d / "a.jxl"
    subprocess.run(["cjxl", str(jpg), str(arc), "--lossless_jpeg=1"], check=True,
                   capture_output=True)
    assert common.has_jbrd_box(arc) and _marks(arc)
    assert tr._codesum_problem(arc)[0] == "none"
    assert tr._codesum_refusal(arc) is None


# ------------------------------------------------ a flipped master, end to end

@needs_tools
def test_decoder_delete_source_refuses_a_flipped_master(tmp_path):
    """U-04. Before: the TIFF of the changed picture written, the master
    deleted, exit 0."""
    _tif, jxl = _master(tmp_path)
    _flip(jxl, tmp_path / "w")
    before = jxl.read_bytes()
    out = tmp_path / HOSTILE / "back [\u51fa]"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl.parent, out, "--mode", "0",
                   "--workers", "1", "--delete-source", "--delete-confirm-off")
    assert rc == 1, log[-3000:]
    assert jxl.exists() and jxl.read_bytes() == before
    assert CHANGED in log and "nothing decoded from it" in log
    assert not list(out.rglob("*.tif")) if out.exists() else True


@needs_tools
def test_recompressor_in_place_refuses_a_flipped_master(tmp_path):
    """U-04. Before: the master replaced by a re-encode of the changed
    picture."""
    _tif, jxl = _master(tmp_path)
    _flip(jxl, tmp_path / "w")
    before = jxl.read_bytes()
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, "--mode", "8",
                   "--distance", "0", "--effort", "2", "--workers", "1",
                   "--no-keep-smaller", "--delete-confirm-off")
    assert rc == 1, log[-3000:]
    assert jxl.read_bytes() == before
    assert CHANGED in log and "nothing made from it" in log


@needs_tools
def test_transcoder_png_export_refuses_a_flipped_master(tmp_path):
    """U-04 on the transcoder: no PNG of the changed picture, the JXL kept."""
    _tif, jxl = _master(tmp_path)
    _flip(jxl, tmp_path / "w")
    before = jxl.read_bytes()
    out = tmp_path / HOSTILE / "png [\u51fa]"
    rc, log = _run(tmp_path, "jxl_jpeg_transcoder.py", jxl.parent, out, "--mode", "0",
                   "--workers", "1", "--force-convert", "--format", "png",
                   "--bit-depth", "16", "--delete-source", "--delete-confirm-off")
    assert rc == 1, log[-3000:]
    assert jxl.read_bytes() == before
    assert CHANGED in log
    assert not (out.exists() and list(out.rglob("*.png")))


@needs_tools
def test_encoder_delete_skipped_never_trusts_a_flipped_master(tmp_path):
    """A master that no longer holds what was written proves nothing: its
    TIFF stays. Before: the TIFF deleted on the strength of the JXL."""
    tif, jxl = _master(tmp_path)
    _flip(jxl, tmp_path / "w")
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", tif.parent, jxl.parent, "--mode", "0",
                   "--distance", "0", "--effort", "1", "--workers", "1",
                   "--delete-source", "--delete-skipped", "--delete-confirm-off")
    assert tif.exists(), log[-3000:]
    assert "Sources DELETED: 0" in log and "KEEP" in log, log[-3000:]
    assert CHANGED in log, log[-3000:]


@needs_tools
def test_decoder_delete_skipped_keeps_a_flipped_master(tmp_path):
    _tif, jxl = _master(tmp_path)
    out = tmp_path / HOSTILE / "back"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl.parent, out, "--mode", "0",
                   "--workers", "1")
    assert rc == 0, log[-3000:]
    before = _flip(jxl, tmp_path / "w")
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl.parent, out, "--mode", "0",
                   "--workers", "1", "--delete-source", "--delete-skipped",
                   "--delete-confirm-off")
    assert jxl.exists() and jxl.read_bytes() == before, log[-3000:]
    assert "KEPT 1 source(s)" in log, log[-3000:]


@needs_tools
def test_recompressor_delete_skipped_never_trusts_a_flipped_output(tmp_path):
    """An existing output whose record fails proves nothing: the source stays."""
    _tif, jxl = _master(tmp_path)
    dest = tmp_path / HOSTILE / "rec [\u51fa]"
    args = ("--mode", "0", "--distance", "0", "--effort", "2", "--workers", "1",
            "--no-keep-smaller")
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, dest, *args)
    assert rc == 0, log[-3000:]
    made = dest / jxl.name
    assert made.exists() and _marks(made) == [_own(made)]
    _flip(made, tmp_path / "w")
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, dest, *args,
                   "--delete-source", "--delete-skipped", "--delete-confirm-off")
    assert jxl.exists(), log[-3000:]
    assert CHANGED in log


# ---------------------------------------------- old masters: as before, counted

@needs_tools
def test_a_master_without_a_record_is_used_as_before_and_counted(tmp_path):
    """D-1b: a master written before 2.31.1 decodes and deletes as it always
    did; the end of the run says how many could not be checked."""
    _tif, jxl = _master(tmp_path)
    _strip_record(jxl)
    out = tmp_path / HOSTILE / "back"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl.parent, out, "--mode", "0",
                   "--workers", "1", "--delete-source", "--delete-confirm-off")
    assert rc == 0, log[-3000:]
    assert not jxl.exists()
    assert (out / (jxl.stem + ".tif")).exists()
    assert f"1 file(s) {SUMMARY}" in log


@needs_tools
def test_a_master_without_a_record_recompresses_in_place_and_gets_one(tmp_path):
    _tif, jxl = _master(tmp_path)
    _strip_record(jxl)
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, "--mode", "8",
                   "--distance", "0", "--effort", "2", "--workers", "1",
                   "--no-keep-smaller", "--delete-confirm-off")
    assert rc == 0, log[-3000:]
    assert _marks(jxl) == [_own(jxl)]
    assert f"1 file(s) {SUMMARY}" in log


# ---------------------------------------------------- inheritance, every route

@needs_tools
def test_decode_then_encode(tmp_path):
    """The TIFF carries no record; its master gets its own."""
    _tif, jxl = _master(tmp_path)
    back = tmp_path / HOSTILE / "back"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl.parent, back, "--mode", "0",
                   "--workers", "1")
    assert rc == 0, log[-3000:]
    tif2 = back / (jxl.stem + ".tif")
    assert _marks(tif2) == []
    again = tmp_path / HOSTILE / "again"
    _encode(tmp_path, back, again)
    j2 = again / jxl.name
    assert _marks(j2) == [_own(j2)]


@needs_tools
def test_recompressor_routes_each_write_their_own(tmp_path):
    _tif, jxl = _master(tmp_path)
    base = tmp_path / HOSTILE
    pol = ("--on-downgrade", "convert", "--on-regeneration", "convert",
           "--on-unknown", "convert", "--no-keep-smaller", "--workers", "1")
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, base / "rec",
                   "--mode", "0", "--distance", "1", "--effort", "3", *pol)
    assert rc == 0, log[-3000:]
    out = base / "rec" / jxl.name
    assert _marks(out) == [_own(out)] and _own(out) != _own(jxl)
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, base / "deriv",
                   "--mode", "0", "--distance", "1", "--effort", "3",
                   "--resize-long", "48", *pol)
    assert rc == 0, log[-3000:]
    derived = list((base / "deriv").rglob("*.jxl"))
    assert derived
    for p in derived:
        assert _marks(p) == [_own(p)]
    ip = base / "inplace"
    ip.mkdir()
    shutil.copy2(jxl, ip / jxl.name)
    rc, log = _run(tmp_path, "jxl_recompressor.py", ip, "--mode", "8", "--distance", "0",
                   "--effort", "2", "--workers", "1", "--no-keep-smaller",
                   "--delete-confirm-off")
    assert rc == 0, log[-3000:]
    assert _marks(ip / jxl.name) == [_own(ip / jxl.name)]


@needs_tools
def test_transcoder_routes(tmp_path):
    """Exports (plain and derivative) carry none; a JPEG/PNG encoded to a
    pixel JXL gets its own; a JPEG archive none, and still rebuilds its JPEG
    byte for byte."""
    _tif, jxl = _master(tmp_path)
    base = tmp_path / HOSTILE
    png_dir, jpg_dir, der_dir = base / "png", base / "jpg", base / "derived jpg"
    for out, extra in ((png_dir, ("--format", "png", "--bit-depth", "16")),
                       (jpg_dir, ("--format", "jpeg")),
                       (der_dir, ("--format", "jpeg", "--to-srgb", "--resize-long", "64"))):
        rc, log = _run(tmp_path, "jxl_jpeg_transcoder.py", jxl.parent, out, "--mode", "0",
                       "--workers", "1", "--force-convert", *extra)
        assert rc == 0, log[-3000:]
    files = [*png_dir.rglob("*.png"), *jpg_dir.rglob("*.jp*g"), *der_dir.rglob("*.jp*g")]
    assert len(files) == 3
    for p in files:
        assert _marks(p) == [], p
    for src, out, extra in ((png_dir, base / "png2jxl", ("--distance", "0")),
                            (jpg_dir, base / "jpg2jxl", ("--distance", "1"))):
        rc, log = _run(tmp_path, "jxl_jpeg_transcoder.py", src, out, "--mode", "0",
                       "--workers", "1", "--force-convert", *extra)
        assert rc == 0, log[-3000:]
        made = list(out.rglob("*.jxl"))
        assert len(made) == 1 and _marks(made[0]) == [_own(made[0])]
    arc_dir = base / "jbrd"
    rc, log = _run(tmp_path, "jxl_jpeg_transcoder.py", jpg_dir, arc_dir, "--mode", "0",
                   "--workers", "1", "--force-transcode")
    assert rc == 0, log[-3000:]
    arc = list(arc_dir.rglob("*.jxl"))
    assert len(arc) == 1 and common.has_jbrd_box(arc[0]) and _marks(arc[0]) == []
    rebuilt = tmp_path / "rebuilt.jpg"
    shutil.copy2(arc[0], tmp_path / "arc.jxl")
    subprocess.run(["djxl", str(tmp_path / "arc.jxl"), str(rebuilt)], check=True,
                   capture_output=True)
    src_jpg = list(jpg_dir.rglob("*.jp*g"))[0]
    assert rebuilt.read_bytes() == src_jpg.read_bytes()


# ------------------------------------------------- R-1 of round 114, and docs

def _quant(v, s):
    return np.rint(v * 65535 / ((1 << s) - 1)).astype(np.uint16)


@pytest.mark.parametrize("bits", [1, 2])
def test_r1_low_sbit_gets_no_tolerance(bits):
    """At 1 significant bit every value is 0 or 1: one step of tolerance let
    any JXL pass. Below 3 bits the comparison is exact."""
    rng = np.random.default_rng(bits)
    a = _quant(rng.integers(0, 1 << bits, (20, 30, 3)), bits)
    b = _quant(rng.integers(0, 1 << bits, (20, 30, 3)), bits)
    assert not np.array_equal(a, b)
    why = tr._significant_bits_reason(a, b, bytes([bits] * 3), np.uint16)
    assert why and f"{bits} significant bits" in why


def test_r1_tolerance_stays_from_3_bits():
    """The control: from 3 bits one step is still allowed."""
    rng = np.random.default_rng(7)
    v = rng.integers(1, 7, (20, 30, 3))
    a, b = _quant(v, 3), _quant(v + 1, 3)
    assert tr._significant_bits_reason(a, b, bytes([3] * 3), np.uint16) is None


def _png16_sbit(arr, sig):
    import zlib

    def chunk(k, d):
        return (struct.pack(">I", len(d)) + k + d
                + struct.pack(">I", zlib.crc32(k + d) & 0xffffffff))
    h, w, _ = arr.shape
    raw = b"".join(b"\0" + arr[y].astype(">u2").tobytes() for y in range(h))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 2, 0, 0, 0))
            + chunk(b"sBIT", bytes([sig] * 3)) + chunk(b"IDAT", zlib.compress(raw))
            + chunk(b"IEND", b""))


@needs_tools
@pytest.mark.parametrize("bits", [1, 2, 3])
@pytest.mark.parametrize("padding", ["shift", "replicate"])
def test_r1_a_sound_low_sbit_png_still_passes(tmp_path, bits, padding):
    """No false alarm: cjxl at d=0 keeps a low-sBIT PNG's bits, and its JXL
    compares equal at that precision, the bits padded by a shift or by
    replication."""
    import imagecodecs
    v = np.random.default_rng(bits).integers(0, 1 << bits, (20, 30, 3))
    a = (v << (16 - bits) if padding == "shift" else _quant(v, bits)).astype(np.uint16)
    png = tmp_path / "s.png"
    png.write_bytes(_png16_sbit(a, bits))
    jxl = tmp_path / "s.jxl"
    subprocess.run(["cjxl", str(png), str(jxl), "-d", "0"], check=True, capture_output=True)
    b = _decode_png(jxl, tmp_path)
    assert b is not None and b.dtype == np.uint16
    if np.array_equal(a, b):
        return
    assert tr._significant_bits_reason(a, b, bytes([bits] * 3), np.uint16) is None


def test_the_411_check_is_said_weaker():
    doc = (REPO / "docs" / "behavior_and_limitations.md").read_text(encoding="utf-8")
    i = doc.index("a 4:1:1 JPEG, like a CMYK")
    near = doc[i:i + 400]
    assert "weaker" in near and "43 %" in near and "63 %" in near


@needs_tools
def test_decoder_keeps_every_page_when_one_page_is_flipped(tmp_path):
    """A split multi-page TIFF: one page's JXL changed stops the whole group
    (nothing decoded, every JXL kept)."""
    import tifffile
    base = tmp_path / HOSTILE
    src = base / "tif"
    src.mkdir(parents=True)
    with tifffile.TiffWriter(str(src / "scan (3).tif")) as w:
        w.write(_picture(1), photometric="rgb")
        w.write(_picture(2), photometric="rgb")
    jdir = base / "jxl"
    _encode(tmp_path, src, jdir)
    pages = sorted(jdir.glob("*.jxl"))
    assert len(pages) == 2, pages
    for p in pages:
        assert _marks(p) == [_own(p)]
    _flip(pages[-1], tmp_path / "w")
    before = {p.name: p.read_bytes() for p in pages}
    out = base / "back"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jdir, out, "--mode", "0",
                   "--workers", "1", "--delete-source", "--delete-confirm-off")
    assert rc == 1, log[-3000:]
    assert {p.name: p.read_bytes() for p in pages} == before
    assert CHANGED in log
    assert not (out.exists() and list(out.rglob("*.tif")))


@needs_tools
def test_transcoder_gates_say_cannot_compare_when_the_record_cannot_be_read(
        tmp_path, monkeypatch):
    """A record that cannot be checked is not called another picture: the
    gates keep with "could not be compared"; a record that names other
    picture data is "not this picture"."""
    _tif, jxl = _master(tmp_path)
    png = jxl.with_suffix(".png")
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    src_png = jxl.parent / "src.png"
    src_png.write_bytes(b"\x89PNG\r\n\x1a\n")
    monkeypatch.setattr(tr, "_codesum_problem", lambda *a, **k: ("unread", "why"))
    assert "could not be compared" in tr._exported_png_keep_reason(jxl, png)
    assert "could not be compared" in tr._converted_pixels_keep_reason(src_png, jxl)
    monkeypatch.setattr(tr, "_codesum_problem", lambda *a, **k: ("bad", CHANGED))
    assert "is not the picture" in tr._exported_png_keep_reason(jxl, png)
    assert "is not this picture" in tr._converted_pixels_keep_reason(src_png, jxl)


# ------------------------------- the checker's corrections (round 115, second pass)

@needs_tools
@pytest.mark.skipif(not shutil.which("magick"), reason="needs ImageMagick (magick)")
def test_m2_thumbnail_refresh_refuses_a_flipped_master(tmp_path):
    """M-2: --refresh-explorer-thumbnails decodes the master to make its
    thumbnail. Before: a flipped master was decoded, its thumbnail of the
    changed picture written into it, '1 written', exit 0. Now: an ERROR, exit
    1, the file as it was (its date too). Big enough to get a thumbnail."""
    _tif, jxl = _master(tmp_path, hw=(1400, 2000))
    before = _flip(jxl, tmp_path / "w")
    mtime = jxl.stat().st_mtime_ns
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, "--mode", "8",
                   "--workers", "1", "--refresh-explorer-thumbnails",
                   "--explorer-thumbnail", "on")
    assert rc == 1, log[-3000:]
    assert jxl.read_bytes() == before and jxl.stat().st_mtime_ns == mtime
    assert CHANGED in log and "left as it is" in log, log[-3000:]
    assert "1 error(s)" in log, log[-3000:]


@needs_tools
@pytest.mark.skipif(not shutil.which("magick"), reason="needs ImageMagick (magick)")
def test_m2_thumbnail_refresh_still_writes_into_a_sound_master(tmp_path):
    """The control: a sound master passes the check, and its record stays
    its own. Round 116 (R-1 of the round 115 re-check): the master is
    encoded WITHOUT a thumbnail, so the refresh really writes one into it."""
    _tif, jxl = _master(tmp_path, hw=(1400, 2000), extra=("--explorer-thumbnail", "off"))
    before = jxl.read_bytes()
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, "--mode", "8",
                   "--workers", "1", "--refresh-explorer-thumbnails",
                   "--explorer-thumbnail", "on")
    assert rc == 0, log[-3000:]
    assert "0 error(s)" in log and "1 written" in log, log[-3000:]
    assert jxl.read_bytes() != before
    assert _marks(jxl) == [_own(jxl)]


@needs_tools
def test_r2_encoder_dry_run_names_the_record_of_a_flipped_master(tmp_path):
    """Round 116 (R-2 of the round 115 re-check): the encoder's --dry-run
    preview of --delete-skipped says the record's own reason for a master
    whose codestream is not what was written, and touches nothing."""
    tif, jxl = _master(tmp_path)
    before = _flip(jxl, tmp_path / "w")
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", tif.parent, jxl.parent, "--mode", "0",
                   "--distance", "0", "--effort", "1", "--workers", "1",
                   "--delete-source", "--delete-skipped", "--delete-confirm-off",
                   "--dry-run")
    flat = " ".join(log.split())
    assert tif.exists() and jxl.read_bytes() == before, log[-3000:]
    assert f"its existing output {jxl.name}: {CHANGED}" in flat, log[-3000:]
    assert "-- it proves nothing" in flat, log[-3000:]


@needs_tools
def test_m2_restamp_moved_never_rewrites_a_flipped_master(tmp_path):
    """M-2, second part: --restamp-moved rewrites a master's XMP in place.
    Before: a flipped master was restamped ('1 rewritten', exit 0). Now:
    RESTAMP REFUSED, nothing decoded, the file as it was."""
    tif, jxl = _master(tmp_path)
    before = _flip(jxl, tmp_path / "w")
    moved = tif.parent.parent / "tif moved [src]"
    os.rename(tif.parent, moved)
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", moved, jxl.parent, "--mode", "0",
                   "--distance", "0", "--effort", "1", "--workers", "1", "--restamp-moved")
    assert rc != 0, log[-3000:]
    assert jxl.read_bytes() == before
    assert "RESTAMP REFUSED" in log and CHANGED in log, log[-3000:]


@needs_tools
def test_m2_restamp_moved_still_restamps_a_sound_master(tmp_path):
    tif, jxl = _master(tmp_path)
    moved = tif.parent.parent / "tif moved [src]"
    os.rename(tif.parent, moved)
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", moved, jxl.parent, "--mode", "0",
                   "--distance", "0", "--effort", "1", "--workers", "1", "--restamp-moved")
    assert rc == 0, log[-3000:]
    assert "RESTAMP REFUSED" not in log
    assert _marks(jxl) == [_own(jxl)]


@needs_tools
def test_n1_decoder_gate_refuses_a_flipped_master_its_tiff_vouches_for(tmp_path):
    """N-1: the decoder's delete gate itself (_delete_decoded_sources). A TIFF
    whose srcsum names the master's CURRENT bytes (as a version before 2.31.1
    wrote it from the flipped master) passes every older check; only the
    record keeps the master. Before: the master deleted."""
    import jxl_tiff_decoder as dec
    _tif, jxl = _master(tmp_path)
    out = tmp_path / HOSTILE / "back"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl.parent, out, "--mode", "0",
                   "--workers", "1")
    assert rc == 0, log[-3000:]
    tif2 = out / (jxl.stem + ".tif")
    before = _flip(jxl, tmp_path / "w")
    old = [t for t in tr._read_creator_and_relation(tif2)[1]
           if str(t).startswith(dec.SRCSUM_PREFIX)]
    assert len(old) == 1, old
    new = dec.SRCSUM_PREFIX + dec._file_content_id([jxl])
    r = tr._run_exiftool_argfile(["-overwrite_original", f"-XMP-dc:Relation-={old[0]}",
                                  f"-XMP-dc:Relation+={new}", str(tif2)])
    assert r.returncode == 0
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jxl.parent, out, "--mode", "0",
                   "--workers", "1", "--delete-source", "--delete-skipped",
                   "--delete-confirm-off")
    assert jxl.exists() and jxl.read_bytes() == before, log[-3000:]
    assert "EARLIER version" not in log, log[-3000:]
    assert "KEPT 1 source(s)" in log and CHANGED in log, log[-3000:]


@needs_tools
def test_n2_recompressor_delete_skipped_keeps_a_flipped_source(tmp_path):
    """N-2, the coder's deviation 5: a sound output does not let a source
    whose own record fails be deleted. Before: the source deleted."""
    _tif, jxl = _master(tmp_path)
    dest = tmp_path / HOSTILE / "rec [out]"
    args = ("--mode", "0", "--distance", "0", "--effort", "2", "--workers", "1",
            "--no-keep-smaller")
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, dest, *args)
    assert rc == 0, log[-3000:]
    made = dest / jxl.name
    assert made.exists() and _marks(made) == [_own(made)]
    before = _flip(jxl, tmp_path / "w")
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, dest, *args,
                   "--delete-source", "--delete-skipped", "--delete-confirm-off")
    assert jxl.exists() and jxl.read_bytes() == before, log[-3000:]
    assert f"the source: {CHANGED}" in log, log[-3000:]


@needs_tools
def test_n2_adopt_never_takes_a_flipped_master(tmp_path):
    """N-2: --provenance adopt with an existing master that carries no
    src/srcsum (its record kept) and a bit flipped: not adopted, not stamped,
    its TIFF kept."""
    tif, jxl = _master(tmp_path)
    toks = tr._read_creator_and_relation(jxl)[1]
    drop = [t for t in toks if str(t).startswith(("jxlphoto-src:", "jxlphoto-srcsum:"))]
    assert drop
    r = tr._run_exiftool_argfile(["-overwrite_original",
                                  *[f"-XMP-dc:Relation-={t}" for t in drop], str(jxl)])
    assert r.returncode == 0
    before = _flip(jxl, tmp_path / "w")
    rc, log = _run(tmp_path, "jxl_tiff_encoder.py", tif.parent, jxl.parent, "--mode", "0",
                   "--distance", "0", "--effort", "1", "--workers", "1",
                   "--provenance", "adopt", "--delete-source", "--delete-skipped",
                   "--delete-confirm-off")
    assert tif.exists(), log[-3000:]
    assert jxl.read_bytes() == before, "the flipped master was stamped"
    assert f"{CHANGED} -- not adopted" in log, log[-3000:]


@needs_tools
@pytest.mark.parametrize("route", ["other-folder", "derivative", "copy-policy"])
def test_n2_recompressor_routes_refuse_a_flipped_source(tmp_path, route):
    """N-2: to another folder with a delete, a derivative, the copy policy
    with a delete: nothing made from a flipped master, the master kept."""
    _tif, jxl = _master(tmp_path)
    before = _flip(jxl, tmp_path / "w")
    out = tmp_path / HOSTILE / f"{route} [out]"
    extra = {
        "other-folder": ("--distance", "1", "--effort", "3", "--on-unknown", "convert",
                         "--delete-source", "--delete-confirm-off"),
        "derivative": ("--distance", "1", "--effort", "3", "--resize-long", "48"),
        "copy-policy": ("--distance", "0", "--effort", "1", "--on-downgrade", "copy",
                        "--on-unknown", "copy", "--delete-source", "--delete-confirm-off"),
    }[route]
    rc, log = _run(tmp_path, "jxl_recompressor.py", jxl.parent, out, "--mode", "0",
                   "--workers", "1", "--no-keep-smaller", *extra)
    assert rc == 1, log[-3000:]
    assert jxl.exists() and jxl.read_bytes() == before
    assert CHANGED in log, log[-3000:]
    assert not (out.exists() and [p for p in out.rglob("*") if p.is_file()])


@needs_tools
@pytest.mark.skipif(sys.platform != "win32", reason="msvcrt byte-range lock")
@pytest.mark.parametrize("script", ["jxl_tiff_decoder.py", "jxl_recompressor.py"])
def test_n2_a_master_that_cannot_be_read_is_never_used(tmp_path, script):
    """N-2, 'unread' end to end: a master another program holds locked is
    neither decoded nor replaced, and its record is never called 'none'."""
    import msvcrt
    _tif, jxl = _master(tmp_path)
    before = jxl.read_bytes()
    size = len(before)
    out = tmp_path / HOSTILE / "back"
    args = (("jxl_tiff_decoder.py", jxl.parent, out, "--mode", "0", "--workers", "1",
             "--delete-source", "--delete-confirm-off")
            if script == "jxl_tiff_decoder.py" else
            ("jxl_recompressor.py", jxl.parent, "--mode", "8", "--distance", "0",
             "--effort", "2", "--workers", "1", "--no-keep-smaller", "--delete-confirm-off"))
    fd = os.open(str(jxl), os.O_RDWR | os.O_BINARY)
    try:
        msvcrt.locking(fd, msvcrt.LK_NBLCK, size)
        rc, log = _run(tmp_path, *args)
    finally:
        os.lseek(fd, 0, 0)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, size)
        os.close(fd)
    assert rc == 1, log[-3000:]
    assert jxl.read_bytes() == before
    assert SUMMARY not in log, log[-3000:]
    assert not (out.exists() and list(out.rglob("*.tif")))


@needs_tools
def test_n8_one_failed_read_of_the_tokens_never_leaves_two_records(tmp_path, monkeypatch):
    """N-8: the recompressor's first read of the source's tokens (in
    convert_one) fails, the next one answers. Before: the new file kept the
    source's record next to its own and was an error ('fails its own
    integrity record'). Now: only its own."""
    import jxl_recompressor as rec
    _tif, jxl = _master(tmp_path)
    dest = tmp_path / HOSTILE / "rec [out]"
    real = rec._read_creator_and_relation
    calls = {"n": 0}

    def flaky(path, *a, **k):
        if (sys._getframe(1).f_code.co_name == "convert_one"
                and os.path.normcase(str(path)) == os.path.normcase(str(jxl))):
            calls["n"] += 1
            if calls["n"] == 1:
                raise OSError("a busy disk")
        return real(path, *a, **k)

    monkeypatch.setattr(rec, "_read_creator_and_relation", flaky)
    for k, v in _env(tmp_path).items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(sys, "argv", [
        "jxl_recompressor.py", str(jxl.parent), str(dest), "--mode", "0",
        "--distance", "1", "--effort", "3", "--workers", "1", "--no-keep-smaller",
        "--on-unknown", "convert", "--on-downgrade", "convert",
        "--on-regeneration", "convert"])
    try:
        rec.main()
        rc = 0
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    assert calls["n"] >= 1, "convert_one never read the tokens"
    made = dest / jxl.name
    assert rc == 0 and made.exists(), rc
    assert _marks(made) == [_own(made)]


@needs_tools
def test_m1_the_documented_way_out_for_a_sound_file_with_an_inherited_record(tmp_path):
    """M-1: a sound JXL that carries another file's record (what a version
    before 2.31.1, or an editor that keeps the XMP, writes from a master) is
    refused; the exiftool line the docs give removes the record, the state is
    then 'none', and the file decodes as before."""
    a = tmp_path / "plain" / "a"
    b = tmp_path / "plain" / "b"
    _tiff(a / "x.tif", seed=1)
    _tiff(b / "x.tif", seed=2)
    _encode(tmp_path, a, a / "jxl")
    _encode(tmp_path, b, b / "jxl")
    ja, jb = a / "jxl" / "x.jxl", b / "jxl" / "x.jxl"
    inherited = _marks(ja)[0]
    r = tr._run_exiftool_argfile(["-overwrite_original", f"-XMP-dc:Relation-={_marks(jb)[0]}",
                                  f"-XMP-dc:Relation+={inherited}", str(jb)])
    assert r.returncode == 0
    assert tr._codesum_problem(jb)[0] == "bad"
    # The command line of docs/troubleshooting.md, as a user types it.
    r = subprocess.run(["exiftool", "-overwrite_original",
                        f"-XMP-dc:Relation-={inherited}", str(jb)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert tr._codesum_problem(jb)[0] == "none"
    rc, log = _run(tmp_path, "jxl_tiff_decoder.py", jb.parent, b / "back", "--mode", "0",
                   "--workers", "1")
    assert rc == 0, log[-3000:]
    assert (b / "back" / "x.tif").exists()
    assert f"1 file(s) {SUMMARY}" in log
