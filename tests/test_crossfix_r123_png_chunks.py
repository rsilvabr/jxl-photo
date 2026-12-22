"""Round 123 (v2.31.1-dev23): a PNG's chunks ride in its JXL (U-16, the
owner's decision D-4), and round 121's leftovers in the transcoder's
metadata copy (M-1, N-1, N-2).

- A PNG -> JXL carries, as `jxlphoto-pngchunk:<type>:<base64>` tokens, the
  chunks a JXL has no place for (pHYs, tIME, sBIT, bKGD, a text chunk that is
  not EXIF/XMP) up to 4 KB of chunk data, and its colour chunks (sRGB, gAMA,
  cHRM, cICP) byte for byte; `jxlphoto-pngchunks:d<bits>c<type>:<types>`
  lists the PNG's chunk types. A faithful PNG export of that JXL puts them
  back, and takes out the colour chunks djxl writes that the PNG did not
  have (sRGB + gAMA + cHRM, or a profile made for a gamma). What does not
  fit stays left out: the PNG is kept (WARNING), as before.
- M-1: an XMP block ExifTool refuses or cannot read back is copied by name
  (dev21's copy), with an INFO line, instead of the file's error.
- N-1: `--compress-metadata` lays a lossy JXL's EXIF out as Brotli again.
- N-2: the marks the last command writes are read back.

REAL cjxl, djxl and exiftool, in hostile folders. The owner's files in
E:\\TESTE\\PNG_varied are used when present (copied, never changed).
"""
import importlib.util
import os
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
HOSTILE = "写真 [r123] 100%off %d (2)"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
OWNER = Path(r"E:\TESTE\PNG_varied")
owner = pytest.mark.skipif(not OWNER.is_dir(), reason="E:\\TESTE\\PNG_varied not present")

_MODS = {}


def _tr():
    if "tr" not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(
                "r123_transcoder", str(SCRIPTS / "jxl_jpeg_transcoder.py"))
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS["tr"] = m
    return _MODS["tr"]


def _run(tmp, script, *args, timeout=900):
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "",
           "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
           "APPDATA": str(tmp / "appdata")}
    (tmp / "appdata").mkdir(exist_ok=True)
    r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _chunks(path):
    d = Path(path).read_bytes()
    assert d[:8] == b"\x89PNG\r\n\x1a\n", path
    i, out = 8, []
    while i + 8 <= len(d):
        n, t = struct.unpack(">I4s", d[i:i + 8])
        out.append((t.decode("latin-1"), d[i + 8:i + 8 + n]))
        i += 12 + n
    return out


def _chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def _png_with(path, extra_before=(), extra_after=(), mode="RGB", seed=3, bits=None):
    """A PNG written by Pillow with the given chunks put in before the first
    IDAT and before IEND. `bits`: the significant bits of each channel (the
    others are zero)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    arr = (rng.random((40, 56, 3 if mode == "RGB" else 4)) * 255).astype(np.uint8)
    if bits:
        arr &= np.array([256 - (1 << (8 - b)) for b in bits], dtype=np.uint8)
    Image.fromarray(arr, mode).save(path)
    d = path.read_bytes()
    first = d.index(b"IDAT") - 4
    iend = d.rindex(b"IEND") - 4
    body = (d[:first] + b"".join(_chunk(k, v) for k, v in extra_before)
            + d[first:iend] + b"".join(_chunk(k, v) for k, v in extra_after) + d[iend:])
    path.write_bytes(body)
    return path


def _icc_of(chunks):
    for k, v in chunks:
        if k == "iCCP":
            i = v.index(b"\x00")
            return zlib.decompress(v[i + 2:])
    return None


# The chunks a round trip may change by design: the image itself (a palette
# PNG comes back RGB, an interlaced one not interlaced), the toolkit's own XMP
# (its marks and History), the profile's container (compared as the profile).
_STRUCTURE = {"IHDR", "PLTE", "tRNS", "IDAT", "IEND", "iDOT"}


def _round_trip_problems(src, back):
    s, b = _chunks(src), _chunks(back)
    xmp = lambda k, v: k == "iTXt" and v.startswith(b"XML:com.adobe.xmp\x00")  # noqa: E731
    s_rest = [(k, v) for k, v in s if k not in _STRUCTURE and k != "iCCP"]
    b_rest = [(k, v) for k, v in b if k not in _STRUCTURE and k != "iCCP" and not xmp(k, v)]
    s_rest = [(k, v) for k, v in s_rest if not xmp(k, v)]
    lost = [k for k, v in s_rest if (k, v) not in b_rest]
    invented = [k for k, v in b_rest if (k, v) not in s_rest]
    icc = (_icc_of(s), _icc_of(b))
    return lost, invented, icc


# ------------------------------------------------------------ U-16 (owner)

@needs_tools
@owner
@pytest.mark.parametrize("distance", ["0", "1"])
def test_u16_the_owner_s_pngs_come_back_with_every_chunk(tmp_path, distance):
    """pngchunks.py over the nine real PNGs: PNG -> JXL -> PNG loses no chunk
    and invents none (the colour chunks included); the profile is the same."""
    src = tmp_path / HOSTILE / "png"
    src.mkdir(parents=True)
    pngs = [p for p in OWNER.iterdir() if p.suffix.lower() == ".png"
            and p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"]
    assert len(pngs) >= 9
    for p in pngs:
        shutil.copy2(p, src / p.name)
    jxls, back = tmp_path / HOSTILE / "jxl", tmp_path / HOSTILE / "back"
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, jxls, "--mode", "0",
                   "--force-convert", "--distance", distance, "--workers", "4")
    assert rc == 0, out[-4000:]
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", jxls, back, "--mode", "0",
                   "--force-convert", "--format", "png", "--workers", "4")
    # A lossy JXL holding an ICC blob AND an alpha channel is refused by the
    # export (an old limit: the float PFM route has no alpha). Nothing else.
    errors = [ln for ln in out.splitlines() if "| ERROR |" in ln]
    refused = "lossy ICC blob with an alpha channel"
    assert all(refused in ln for ln in errors), out[-4000:]
    assert rc == (1 if errors else 0), out[-4000:]
    bad = {}
    for p in pngs:
        b = back / (p.stem + ".png")
        if any(p.stem in ln for ln in errors):
            continue
        assert b.is_file(), b
        lost, invented, icc = _round_trip_problems(src / p.name, b)
        if lost or invented or icc[0] != icc[1]:
            bad[p.name] = (lost, invented, None if icc[0] == icc[1] else
                           (len(icc[0] or b""), len(icc[1] or b"")))
    assert not bad, bad
    # Round 117's verifier sees no PNG chunk difference either way.
    logs = "".join(p.read_text(encoding="utf-8", errors="replace")
                   for p in (tmp_path / "logs").rglob("*.log"))
    bad_lines = [ln for ln in logs.splitlines() if ">metadata" in ln and "PNG chunk" in ln]
    assert not bad_lines, bad_lines[:10]


# ------------------------------------------------------------ U-16 (synthetic)

_ALL = [(b"pHYs", struct.pack(">IIB", 2835, 2835, 1)),
        (b"tIME", bytes.fromhex("07ea0c0912000a")),
        (b"sBIT", b"\x08\x08\x08"),
        (b"bKGD", struct.pack(">HHH", 10, 20, 30)),
        (b"gAMA", struct.pack(">I", 45455)),
        (b"tEXt", b"Software\x00a [r123] tool"),
        (b"zTXt", b"Comment\x00\x00" + zlib.compress("写真 note".encode("utf-8"))),
        (b"iTXt", b"Title\x00\x00\x00\x00" + "題名 [x]".encode("utf-8"))]


@needs_tools
def test_u16_every_token_class_round_trips_and_the_png_may_be_deleted(tmp_path):
    root = tmp_path / HOSTILE
    png = _png_with(root / "in" / "all [1].png", extra_before=_ALL[:5],
                    extra_after=_ALL[5:])
    keep = png.read_bytes()
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", png.parent, root / "jxl", "--mode",
                   "0", "--force-convert", "--distance", "0", "--workers", "1",
                   "--delete-source", "--delete-confirm-off")
    assert rc == 0, out[-4000:]
    assert not png.exists(), out[-3000:]        # everything rides: deleted
    jxl = root / "jxl" / "all [1].jxl"
    tr = _tr()
    rel = tr._common._read_creator_and_relation(tr._G, jxl)[1]
    layout, chunks = tr._png_chunk_tokens_of(rel)
    assert layout[:2] == (8, 2)
    assert sorted(k for k, _ in chunks) == sorted(k.decode() for k, _ in _ALL)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", root / "jxl", root / "back", "--mode",
                   "0", "--force-convert", "--format", "png", "--workers", "1")
    assert rc == 0, out[-4000:]
    back = root / "back" / "all [1].png"
    (root / "orig.png").write_bytes(keep)
    lost, invented, _icc = _round_trip_problems(root / "orig.png", back)
    assert not lost and not invented, (lost, invented)
    assert not [d for d in tr._common._metadata_diff(tr._G, str(jxl), str(back), "jxl->png")
                if d[0] == "PNG chunk"]


@needs_tools
@pytest.mark.parametrize("drop", ["pHYs", "tIME", "sBIT", "bKGD", "gAMA", "tEXt", "zTXt",
                                  "iTXt"])
def test_u16_the_verifier_sees_each_chunk_class_missing_from_an_export(tmp_path, drop):
    root = tmp_path / HOSTILE
    png = _png_with(root / "in" / "v.png", extra_before=_ALL[:5], extra_after=_ALL[5:])
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", png.parent, root / "jxl", "--mode",
                   "0", "--force-convert", "--distance", "0", "--workers", "1")
    assert rc == 0, out[-4000:]
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", root / "jxl", root / "back", "--mode",
                   "0", "--force-convert", "--format", "png", "--workers", "1")
    assert rc == 0, out[-4000:]
    back = root / "back" / "v.png"
    d = back.read_bytes()
    out_b, i = d[:8], 8
    while i < len(d):
        n, t = struct.unpack(">I4s", d[i:i + 8])
        whole = d[i:i + 12 + n]
        if not (t.decode() == drop and not whole[8:].startswith(b"XML:com.adobe.xmp")):
            out_b += whole
        i += 12 + n
    back.write_bytes(out_b)
    tr = _tr()
    diffs = tr._common._metadata_diff(tr._G, str(root / "jxl" / "v.jxl"), str(back),
                                      "jxl->png")
    assert ("PNG chunk", drop, "lost") in [d[:3] for d in diffs], diffs


@needs_tools
def test_u16_the_verifier_sees_a_token_missing_from_the_jxl(tmp_path):
    root = tmp_path / HOSTILE
    png = _png_with(root / "in" / "t.png", extra_before=_ALL[:1])
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", png.parent, root / "jxl", "--mode",
                   "0", "--force-convert", "--distance", "0", "--workers", "1")
    assert rc == 0, out[-4000:]
    jxl = root / "jxl" / "t.jxl"
    tr = _tr()
    rel = tr._common._read_creator_and_relation(tr._G, jxl)[1]
    tok = [t for t in rel if t.startswith("jxlphoto-pngchunk:pHYs:")][0]
    r = subprocess.run(["exiftool", "-overwrite_original", f"-XMP-dc:Relation-={tok}",
                        jxl.name], cwd=jxl.parent, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    diffs = tr._common._metadata_diff(tr._G, str(png), str(jxl), "png->jxl")
    assert ("PNG chunk", "pHYs", "lost") in [d[:3] for d in diffs], diffs


@needs_tools
def test_u16_a_16_bit_png_export_replaces_its_jxl_only_with_every_chunk(tmp_path):
    """The 16-bit PNG export's delete gate: the JXL goes when the PNG holds
    every chunk its tokens carry; one whose token cannot be put back (an sBIT
    of 8 bits in a 16-bit export is fine, a bKGD of an 8-bit PNG is not) is
    kept with the reason."""
    root = tmp_path / HOSTILE
    src = root / "in"
    _png_with(src / "ok [1].png", extra_before=[_ALL[0], _ALL[1]], extra_after=[_ALL[5]])
    _png_with(src / "bkgd [2].png", extra_before=[_ALL[0], _ALL[3]])
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, root / "jxl", "--mode", "0",
                   "--force-convert", "--distance", "0", "--workers", "1")
    assert rc == 0, out[-4000:]
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", root / "jxl", root / "back", "--mode",
                   "0", "--force-convert", "--format", "png", "--bit-depth", "16",
                   "--workers", "1", "--delete-source", "--delete-confirm-off")
    assert rc == 0, out[-4000:]
    flat = " ".join(out.split())
    assert not (root / "jxl" / "ok [1].jxl").exists(), out[-4000:]
    assert (root / "jxl" / "bkgd [2].jxl").exists(), out[-4000:]
    assert "does not hold every chunk the JXL carries of its PNG: bKGD lost" in flat, out
    assert ("pHYs", _ALL[0][1]) in _chunks(root / "back" / "ok [1].png")


@needs_tools
def test_u16_past_the_budget_the_png_is_kept_and_said(tmp_path):
    root = tmp_path / HOSTILE
    big = (b"tEXt", b"Comment\x00" + b"x" * 5000)
    png = _png_with(root / "in" / "big.png", extra_before=[_ALL[0], big])
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", png.parent, root / "jxl", "--mode",
                   "0", "--force-convert", "--distance", "0", "--workers", "1",
                   "--delete-source", "--delete-confirm-off")
    assert png.exists(), out[-3000:]
    assert "Not carried" in out and "past what the JXL carries" in out, out[-3000:]
    tr = _tr()
    rel = tr._common._read_creator_and_relation(tr._G, root / "jxl" / "big.jxl")[1]
    assert any(t.startswith("jxlphoto-pngchunk:pHYs:") for t in rel)


@needs_tools
def test_u16_the_decoder_and_a_jpeg_export_carry_no_png_chunk_token(tmp_path):
    root = tmp_path / HOSTILE
    png = _png_with(root / "in" / "d.png", extra_before=_ALL[:2])
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", png.parent, root / "jxl", "--mode",
                   "0", "--force-convert", "--distance", "0", "--workers", "1")
    assert rc == 0, out[-4000:]
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", root / "jxl", root / "tif", "--mode", "0",
                   "--workers", "1")
    assert rc == 0, out[-4000:]
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", root / "jxl", root / "jpg", "--mode",
                   "0", "--force-convert", "--format", "jpeg", "--workers", "1")
    assert rc == 0, out[-4000:]
    tr = _tr()
    for f in (root / "tif" / "d.tif", root / "jpg" / "d.jpg"):
        r = subprocess.run(["exiftool", "-s3", "-XMP-dc:Relation", f.name], cwd=f.parent,
                           capture_output=True, text=True, encoding="utf-8")
        assert "jxlphoto-pngchunk" not in r.stdout, (f.name, r.stdout)


def test_u16_the_colour_chunks_stay_when_the_jxl_s_colour_is_not_the_png_s(tmp_path,
                                                                          monkeypatch):
    tr = _tr()
    rel = ["jxlphoto-pngchunks:d8c2:IHDR,gAMA,IDAT,IEND",
           "jxlphoto-pngchunk:gAMA:" + "AACxjw==",
           "jxlphoto-derived:2048px"]
    monkeypatch.setattr(tr, "_header_fields", lambda p: {"icc": False})
    wanted, colour_fixed, not_back = tr._png_restore_plan(rel, Path("x.jxl"), (8, 2))
    assert colour_fixed is False and wanted == [] and not_back[0][0] == "gAMA"
    wanted, colour_fixed, not_back = tr._png_restore_plan(rel[:2], Path("x.jxl"), (8, 2))
    assert colour_fixed is True and wanted == [("gAMA", bytes.fromhex("0000b18f"))]
    # A JXL that holds a profile while its PNG had none: not the PNG's colour.
    monkeypatch.setattr(tr, "_header_fields", lambda p: {"icc": True})
    assert tr._png_restore_plan(rel[:2], Path("x.jxl"), (8, 2))[1] is False


# ------------------------------------------------------------ M-1, N-1, N-2

_SIG = b"http://ns.adobe.com/xap/1.0/\x00"
_W = (b"<?xpacket begin='\xef\xbb\xbf' id='W5M0MpCehiHzreSzNTczkc9d'?>\n"
      b"<x:xmpmeta xmlns:x='adobe:ns:meta/'>\n"
      b"<rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'>\n")
_E = b"</rdf:RDF>\n</x:xmpmeta>\n<?xpacket end='r'?>"
_D = (b" <rdf:Description rdf:about='' xmlns:dc='http://purl.org/dc/elements/1.1/' "
      b"xmlns:xmp='http://ns.adobe.com/xap/1.0/'>\n")
_PACKETS = {
    "nuls": b"\x00" * 64,
    "notxml": b"hello world, not xml at all",
    "trunc": _W + _D + b"  <xmp:Rating>3</xmp:Rating>\n  <dc:format>image/jpeg",
    "badclose": _W + _D + b"  <xmp:Rating>3</xmp:Label>\n </rdf:Description>\n" + _E,
}


def _jpeg_with_xmp(path, packet):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 48), (90, 120, 30)).save(path, quality=90)
    d = path.read_bytes()
    p = _SIG + packet
    path.write_bytes(d[:2] + b"\xff\xe1" + struct.pack(">H", len(p) + 2) + p + d[2:])
    return path


@needs_tools
@pytest.mark.parametrize("delete", [False, True], ids=["keep", "delete"])
def test_m1_a_damaged_xmp_packet_is_copied_by_name_and_every_mark_is_there(tmp_path,
                                                                           delete):
    root = tmp_path / HOSTILE
    src = root / "in"
    for k, p in _PACKETS.items():
        _jpeg_with_xmp(src / f"{k} [x].jpg", p)
    args = [src, root / "jxl", "--mode", "0", "--force-convert", "--distance", "1",
            "--from-jpeg", "--workers", "1"]
    if delete:
        args += ["--delete-source", "--delete-confirm-off"]
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", *args)
    assert "Traceback" not in out
    assert rc == 0, out[-5000:]
    assert out.count("XMP copied by name") >= 2, out[-5000:]
    tr = _tr()
    for k in _PACKETS:
        jxl = root / "jxl" / f"{k} [x].jxl"
        assert jxl.is_file(), (k, out[-3000:])
        rel = tr._common._read_creator_and_relation(tr._G, jxl)[1]
        names = {t.split(":")[0] for t in rel}
        # No jxlphoto-origin: a source whose marks cannot be read gets none
        # (#753), as with dev21.
        assert {"jxlphoto-src", "jxlphoto-srcsum", "jxlphoto-codesum"} <= names, (k, rel)


def test_n2_a_warning_that_is_not_minor_is_seen(tmp_path):
    tr = _tr()

    class R:
        stdout = ""
        stderr = "Warning: Invalid XMP data for XMP:XMP - x.jxl\n"
    assert tr._xmp_edits_skipped(R())
    R.stderr = "Warning: Error parsing XMP - x.jxl"
    assert tr._xmp_edits_skipped(R())
    R.stderr = "Warning: [minor] Empty XMP"
    assert tr._xmp_edits_skipped(R())
    R.stderr = "Warning: Bad PreviewIFD directory"
    assert not tr._xmp_edits_skipped(R())


@needs_tools
def test_n2_a_mark_the_last_command_did_not_write_is_found(tmp_path, monkeypatch):
    tr = _tr()
    f = _jpeg_with_xmp(tmp_path / HOSTILE / "m.jpg", _W + _D + b" </rdf:Description>\n" + _E)
    r = subprocess.run(["exiftool", "-overwrite_original", "-XMP-dc:Relation+=jxlphoto-a:1",
                        f.name], cwd=f.parent, capture_output=True, text=True)
    assert r.returncode == 0
    assert tr._marks_not_written(["-XMP-dc:Relation+=jxlphoto-a:1"], f) == ""
    assert "not in the file" in tr._marks_not_written(
        ["-XMP-dc:Relation+=jxlphoto-a:1", "-XMP-dc:Relation+=jxlphoto-b:2"], f)


@needs_tools
def test_n1_compress_metadata_writes_a_brotli_exif_box_on_the_lossy_route(tmp_path):
    root = tmp_path / HOSTILE
    src = root / "in" / "c.jpg"
    src.parent.mkdir(parents=True)
    img = Image.new("RGB", (64, 48), (10, 120, 200))
    exif = Image.Exif()
    exif[0x010F] = "Maker [x]"
    exif[0x0110] = "Model 写真"
    img.save(src, quality=90, exif=exif.tobytes())
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src.parent, root / "jxl", "--mode",
                   "0", "--force-convert", "--distance", "1", "--from-jpeg",
                   "--compress-metadata", "--workers", "1")
    assert rc == 0, out[-4000:]
    d = (root / "jxl" / "c.jxl").read_bytes()
    boxes, i = [], 0
    while i + 8 <= len(d):
        n, t = struct.unpack(">I4s", d[i:i + 8])
        inner = d[i + 8:i + 12] if t == b"brob" else b""
        boxes.append((t, inner))
        if n == 0:
            break
        i += n
    assert (b"brob", b"Exif") in boxes, boxes


@needs_tools
def test_n7_a_png_with_sbit_under_8_comes_back_as_an_8_bit_png_with_its_bkgd(tmp_path):
    """The checker's N-7: sBIT 5/6/5 makes cjxl write a 6-bit JXL; its PNG
    export was a 16-bit PNG, where the 8-bit bKGD names no colour and was not
    put back. A master of 8 bits or fewer is exported as an 8-bit PNG."""
    root = tmp_path / HOSTILE
    png = _png_with(root / "in" / "sbit [565].png",
                    extra_before=[(b"sBIT", b"\x05\x06\x05"),
                                  (b"bKGD", b"\x00\x01\x00\x02\x00\x03")],
                    bits=(5, 6, 5))         # a true sBIT (round 130, #1136)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", png.parent, root / "jxl", "--mode",
                   "0", "--force-convert", "--distance", "0", "--workers", "1")
    assert rc == 0, out[-4000:]
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", root / "jxl", root / "back", "--mode",
                   "0", "--format", "png", "--from-jxl", "--workers", "1")
    assert rc == 0, out[-4000:]
    back = root / "back" / "sbit [565].png"
    assert _chunks(back)[0][1][8] == 8, "an 8-bit PNG"
    lost, invented, _icc = _round_trip_problems(png, back)
    assert not lost and not invented, (lost, invented)
