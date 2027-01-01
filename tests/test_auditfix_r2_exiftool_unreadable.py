#!/usr/bin/env python3
"""R2 of the 2026-11-30 audit fixes (2.31.1-dev5): an answer ExifTool could
not parse is "cannot tell", never "no tag" — in ONE helper
(_exiftool_unreadable, the owner's decision #11) — and a "cannot tell" is
never cached.

  A-011  the provenance batch read a master whose XMP ExifTool cannot parse
         as "answered, no marker": with --overwrite every backend wrote over
         what was another photo's only copy. The engine now asks -Warning
         -Error and such an entry is unread -> refused.
  A-090  the other batch readers had the same hole (encode record, page
         groups, page counts, derived label, profile preview).
  A-087  the decoder's multipage reader left a file with NO entry (or one
         that came back under another path) standalone, deletable alone.
  A-012  _source_tags read the same XMP as "no token": JXL -> 16-bit PNG
         --delete-source deleted the master; a JPEG export was "OK" without
         its XMP.
  A-044  `-XMP<=` of a block ExifTool refuses ("Invalid XMP data", exit 0)
         wrote nothing: the master was OK without the TIFF's XMP and the TIFF
         was deleted.
  A-048  the encoder's reads of the extracted XMP answered [] / "" / None
         when the read failed.
  A-047  the cautious ICC probe took a cjxl that could not WRITE its test
         file for a profile verdict and cached "skip" for good.
  A-093  _tool_version kept a probe's None for the whole process.

Real codecs and ExifTool, in a folder named with Japanese, [ ], a space and
"100%off %d". Pre-fix proof: the whole base commit extracted beside this file.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import jxl_photo_common as common  # noqa: E402
import jxl_jpeg_transcoder as tr  # noqa: E402
import jxl_recompressor as rec  # noqa: E402
import jxl_tiff_decoder as dec  # noqa: E402
import jxl_tiff_encoder as enc  # noqa: E402

real = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool", "magick")),
    reason="needs cjxl, djxl, exiftool and magick")

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"


# ----------------------------------------------------------------- helpers
def _md5(p) -> str:
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def _env(tmp_path):
    return {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
            "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"), "APPDATA": str(tmp_path / "appdata")}


def _run(tmp_path, script, *args):
    r = subprocess.run([sys.executable, str(REPO / script), *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=900, env=_env(tmp_path), stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def _xmp_packet(caption: str) -> bytes:
    return ("<?xpacket begin='﻿' id='W5M0MpCehiHzreSzNTczkc9d'?>"
            "<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF "
            "xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'>"
            "<rdf:Description rdf:about='' xmlns:dc='http://purl.org/dc/elements/1.1/'>"
            f"<dc:title><rdf:Alt><rdf:li xml:lang='x-default'>{caption}</rdf:li></rdf:Alt>"
            "</dc:title><dc:relation><rdf:Bag><rdf:li>user value</rdf:li></rdf:Bag>"
            "</dc:relation></rdf:Description></rdf:RDF></x:xmpmeta>"
            "<?xpacket end='w'?>").encode("utf-8")


def _tiff(path: Path, seed: int, caption: str, xmp: bytes = None):
    rng = np.random.default_rng(seed)
    a = rng.integers(0, 65535, (40, 56, 3), dtype=np.uint16)
    xmp = _xmp_packet(caption) if xmp is None else xmp
    tifffile.imwrite(str(path), a, photometric="rgb",
                     extratags=[(700, 1, len(xmp), xmp, True)])


def _break_xmp(path: Path):
    """One byte changed in the XMP packet: ExifTool can no longer parse it,
    the image itself is intact."""
    data = bytearray(Path(path).read_bytes())
    s = bytes(data).find(b"<x:xmpmeta")
    assert s >= 0, f"no XMP packet in {path}"
    data[s:s + 10] = b"<x:xmpmet!"
    Path(path).write_bytes(bytes(data))


@pytest.fixture(scope="module")
def photos(tmp_path_factory):
    """Masters of two photos A and B (the encoder, d=1), and B decoded to a
    TIFF (the decoder). Every test copies what it needs."""
    tmp = tmp_path_factory.mktemp("r2")
    root = tmp / HOSTILE / "masters"
    root.mkdir(parents=True)
    _tiff(root / "A 写真 [1].tif", 1, "写真 A")
    _tiff(root / "B 写真 [2].tif", 2, "写真 B")
    rc, out = _run(tmp, "jxl_tiff_encoder.py", root, "--mode", "0", "--workers", "1",
                   "--distance", "1", "--no-preflight")
    assert rc == 0, out[-3000:]
    dtif = tmp / HOSTILE / "decoded"
    dtif.mkdir()
    shutil.copy2(root / "B 写真 [2].jxl", dtif / "B 写真 [2].jxl")
    rc, out = _run(tmp, "jxl_tiff_decoder.py", dtif, "--mode", "0", "--workers", "1",
                   "--no-preview")
    assert rc == 0, out[-3000:]
    btif = next(p for p in dtif.rglob("*.tif"))
    return {"A_tif": root / "A 写真 [1].tif", "B_tif": root / "B 写真 [2].tif",
            "A_jxl": root / "A 写真 [1].jxl", "B_jxl": root / "B 写真 [2].jxl",
            "B_decoded_tif": btif, "tmp": tmp}


def _work(tmp_path, *parts):
    d = tmp_path / HOSTILE
    for p in parts:
        d = d / p
    d.mkdir(parents=True, exist_ok=True)
    return d


# ============================================================ item 1: the helper
@pytest.mark.parametrize("text, hit", [
    ("Warning: XMP format error (no closing tag for x:xmpmet) - a.jxl", True),
    (["Warning: [minor] Empty XMP", "XMP format error (no closing tag)"], True),
    ("Invalid XMP data for XMP:XMP", True),
    ("Warning: Truncated JUMBF box", True),
    ("Warning: JPEG format error", False),       # image data cut; metadata read
    ("Warning: [minor] Empty XMP - x.jxl", False),
    ("Warning: [minor] Error reading GainMap image/jpeg from trailer", False),
    ("Warning: [minor] Fixed incorrect URI for xmlns:MicrosoftPhoto", False),
    ("Warning: Invalid PrintIM header", False),
    ("Warning: Invalid XMP encoding marker - x.xmp", False),   # UTF-16: read in full
    ("Warning: Bad offset for IFD1 BitsPerSample", False),
    ("", False), (None, False), ([], False),
])
def test_the_one_helper_knows_an_unparsed_answer_and_never_a_minor_one(text, hit):
    assert bool(common._exiftool_unreadable(text)) is hit


def test_every_batch_head_asks_warning_and_error_once():
    head = common._batch_head(common._RELATION_BATCH_HEAD)
    assert head[:len(common._RELATION_BATCH_HEAD)] == common._RELATION_BATCH_HEAD
    assert head.count("-Warning") == 1 and head.count("-Error") == 1
    assert common._batch_head(head) == head


# ============================================= A-011: the four overwrite guards
@real
@pytest.mark.parametrize("broken", [True, False], ids=["broken_xmp", "control"])
def test_a011_encoder_refuses_to_write_over_an_unreadable_master(photos, tmp_path, broken):
    w = _work(tmp_path, "enc")
    shutil.copy2(photos["A_tif"], w / "A 写真 [1].tif")
    target = w / "A 写真 [1].jxl"
    shutil.copy2(photos["B_jxl"], target)            # B's only copy, at A's name
    if broken:
        _break_xmp(target)
    before = _md5(target)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", w, "--mode", "8", "--workers", "1",
                   "--distance", "1", "--overwrite", "--no-preflight")
    assert _md5(target) == before, f"B's master was written over:\n{out[-3000:]}"
    if broken:
        assert "could not be read" in out, out[-3000:]


@real
@pytest.mark.parametrize("broken", [True, False], ids=["broken_xmp", "control"])
def test_a011_recompressor_refuses_to_write_over_an_unreadable_master(photos, tmp_path, broken):
    src = _work(tmp_path, "rec", "in")
    dst = _work(tmp_path, "rec", "out")
    shutil.copy2(photos["A_jxl"], src / "A 写真 [1].jxl")
    target = dst / "A 写真 [1].jxl"
    shutil.copy2(photos["B_jxl"], target)
    if broken:
        _break_xmp(target)
    before = _md5(target)
    rc, out = _run(tmp_path, "jxl_recompressor.py", src, dst, "--mode", "2", "--workers", "1",
                   "--distance", "2", "--overwrite", "--on-unknown", "convert",
                   "--on-regeneration", "convert", "--on-downgrade", "convert",
                   "--no-keep-smaller", "--no-preflight")
    assert _md5(target) == before, f"B's master was written over:\n{out[-3000:]}"
    if broken:
        assert "could not be read" in out, out[-3000:]


@real
@pytest.mark.parametrize("broken", [True, False], ids=["broken_xmp", "control"])
def test_a011_decoder_refuses_to_write_over_an_unreadable_tiff(photos, tmp_path, broken):
    src = _work(tmp_path, "dec", "in")
    dst = _work(tmp_path, "dec", "out")
    shutil.copy2(photos["A_jxl"], src / "A 写真 [1].jxl")
    target = dst / "A 写真 [1].tif"
    shutil.copy2(photos["B_decoded_tif"], target)    # B's TIFF at A's name
    if broken:
        _break_xmp(target)
    before = _md5(target)
    rc, out = _run(tmp_path, "jxl_tiff_decoder.py", src, dst, "--mode", "0", "--workers", "1",
                   "--overwrite", "--no-preview")
    assert _md5(target) == before, f"B's TIFF was written over:\n{out[-3000:]}"
    if broken:
        assert "could not be read" in out, out[-3000:]


@real
@pytest.mark.parametrize("broken", [True, False], ids=["broken_xmp", "control"])
def test_a011_transcoder_refuses_to_write_over_an_unreadable_master(photos, tmp_path, broken):
    from PIL import Image
    src = _work(tmp_path, "tra", "in")
    dst = _work(tmp_path, "tra", "out")
    rng = np.random.default_rng(3)
    Image.fromarray(rng.integers(0, 255, (40, 56, 3), dtype=np.uint8)).save(
        src / "A 写真 [1].jpg", quality=90)
    target = dst / "A 写真 [1].jxl"
    shutil.copy2(photos["B_jxl"], target)
    if broken:
        _break_xmp(target)
    before = _md5(target)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, dst, "--mode", "0", "--workers", "1",
                   "--overwrite", "--force-transcode")
    assert _md5(target) == before, f"B's master was written over:\n{out[-3000:]}"
    if broken:
        assert "could not be read" in out, out[-3000:]


# ================================================= A-090: the other batch readers
@real
def test_a090_every_batch_reader_says_cannot_tell_for_an_unparsed_xmp(photos, tmp_path):
    d = _work(tmp_path, "readers")
    good, bad = d / "good 写真.jxl", d / "bad 写真 [x].jxl"
    shutil.copy2(photos["A_jxl"], good)
    shutil.copy2(photos["A_jxl"], bad)
    _break_xmp(bad)
    for mod in (enc, dec, tr, rec):
        mod.setup_logger()
    paths = [good, bad]
    prov = common._read_source_markers_batch(enc, paths)
    assert prov[str(bad)].get("unread") is True and not prov[str(good)].get("unread")
    assert prov[str(good)]["src"]
    params = rec._read_encode_params_batch(paths)
    assert params[str(bad)]["unread"] is True, params[str(bad)]
    assert params[str(good)]["unread"] is False and params[str(good)]["params"]
    assert enc._read_encode_distance_batch(paths)[str(bad)] is False
    assert common._read_derived_markers_batch(rec, paths)[str(bad)] is False
    assert common._read_derived_markers_batch(rec, paths)[str(good)] is None
    _mpg, complete = rec._read_mpg_markers(paths)
    assert complete is False
    _pages, complete = rec._read_mpg_pages_batch(paths)
    assert complete is False
    _mpg, complete = rec._read_mpg_markers([good])
    assert complete is True
    dec._mpg_marker_failures.clear()
    dec._read_multipage_markers_batch(paths)
    assert os.path.normcase(str(bad)) in dec._mpg_marker_failures
    assert os.path.normcase(str(good)) not in dec._mpg_marker_failures
    dec._mpg_marker_failures.clear()
    assert os.path.normcase(str(bad)) in dec._xmp_icc_jxls_batch(paths)


@real
def test_a090_recompressor_leaves_a_master_with_unparsed_xmp_as_it_is(photos, tmp_path):
    src = _work(tmp_path, "rec_unread", "in")
    dst = _work(tmp_path, "rec_unread", "out")
    bad = src / "A 写真 [1].jxl"
    shutil.copy2(photos["A_jxl"], bad)
    _break_xmp(bad)
    before = _md5(bad)
    rc, out = _run(tmp_path, "jxl_recompressor.py", src, dst, "--mode", "2", "--workers", "1",
                   "--distance", "2", "--on-unknown", "convert", "--on-regeneration", "convert",
                   "--no-preflight")
    assert rc == 1, out[-3000:]
    assert "encode record could not be read" in out, out[-3000:]
    assert _md5(bad) == before
    assert not list(dst.rglob("*.jxl")), list(dst.rglob("*"))


def _fake_batch(answer_for):
    """A _run_captured that answers each batch argfile with
    answer_for(paths) -> list of entries, exit 0."""
    def fake(cmd, timeout, text=False, input=None, stall=None, **k):
        lines = Path(cmd[2]).read_text(encoding="utf-8").splitlines()
        paths = [ln for ln in lines if ln and not ln.startswith("-")
                 and ln not in ("FileName=UTF8", "UTF8", "utf8")]
        return subprocess.CompletedProcess(cmd, 0, json.dumps(answer_for(paths)), "")
    return fake


@pytest.mark.parametrize("how", ["missing", "other_path"])
def test_a087_decoder_multipage_reader_never_takes_a_missing_entry_for_standalone(
        tmp_path, monkeypatch, how):
    d = tmp_path / HOSTILE
    paths = [d / f"走査 [2]_page{i}.jxl" for i in range(3)]

    def answer(asked):
        out = []
        for p in asked:
            if p.endswith("page2.jxl"):
                if how == "missing":
                    continue
                p = p.replace("page2", "page9")      # a path this run did not ask about
            out.append({"SourceFile": p, "Relation": ["jxlphoto-mpg:g1", "jxlphoto-pages:3"]})
        return out

    monkeypatch.setattr(dec, "_run_captured", _fake_batch(answer))
    dec.setup_logger()
    dec._mpg_marker_failures.clear()
    try:
        dec._read_multipage_markers_batch(paths)
        assert os.path.normcase(str(paths[2])) in dec._mpg_marker_failures
        assert os.path.normcase(str(paths[0])) not in dec._mpg_marker_failures
    finally:
        dec._mpg_marker_failures.clear()


# ============================================== A-012: the per-file reader
@real
def test_a012_source_tags_raises_on_an_unparsed_xmp_and_caches_nothing(photos, tmp_path):
    d = _work(tmp_path, "tags")
    bad = d / "bad 写真 [x].jxl"
    shutil.copy2(photos["A_jxl"], bad)
    _break_xmp(bad)
    old = os.path.getmtime(bad) - 60
    os.utime(bad, (old, old))                       # settled: cacheable
    tr._SOURCE_TAGS_CACHE.clear()
    with pytest.raises(RuntimeError, match="could not"):
        tr._read_creator_and_relation(bad)
    assert not tr._SOURCE_TAGS_CACHE
    good = d / "good.jxl"
    shutil.copy2(photos["A_jxl"], good)
    _c, tokens = tr._read_creator_and_relation(good)
    assert any(t.startswith("jxlphoto-src:") for t in tokens)


@real
@pytest.mark.parametrize("broken", [True, False], ids=["broken_xmp", "control"])
def test_a012_png16_delete_keeps_a_master_whose_xmp_cannot_be_read(photos, tmp_path, broken):
    src = _work(tmp_path, "png", "in")
    out_dir = _work(tmp_path, "png", "out")
    m = src / "A 写真 [1].jxl"
    shutil.copy2(photos["A_jxl"], m)
    if broken:
        _break_xmp(m)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, out_dir, "--mode", "0",
                   "--workers", "1", "--format", "png", "--bit-depth", "16", "--from-jxl",
                   "--delete-source", "--delete-confirm-off")
    if broken:
        assert m.exists(), f"the master was deleted:\n{out[-3000:]}"
    else:
        assert not m.exists(), f"control: an ordinary master is still deleted\n{out[-3000:]}"


@real
def test_a012_jpeg_export_of_an_unparsed_master_is_an_error(photos, tmp_path):
    src = _work(tmp_path, "jpg", "in")
    out_dir = _work(tmp_path, "jpg", "out")
    m = src / "A 写真 [1].jxl"
    shutil.copy2(photos["A_jxl"], m)
    _break_xmp(m)
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", src, out_dir, "--mode", "0",
                   "--workers", "1", "--format", "jpeg", "--from-jxl")
    assert rc != 0, f"an export without its XMP was reported OK:\n{out[-3000:]}"
    assert not list(out_dir.rglob("*.jpg")), list(out_dir.rglob("*"))


# ======================================= A-044: -XMP<= refused, end to end
# F3-1/p12's packet: its first 420 bytes are read by `-o x.xmp -b -XMP` and
# then refused by `-XMP<=` ("Invalid XMP data for XMP:XMP", exit 0); its first
# 150 are refused already by the extraction ("XMP format error", then
# "Nothing to write" — read as "no XMP" before).
_P12_PACKET = ('<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
               '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
               '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
               '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/" '
               'xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:Rating="5">'
               '<dc:title><rdf:Alt><rdf:li xml:lang="x-default">菜の花 title</rdf:li></rdf:Alt>'
               '</dc:title><dc:subject><rdf:Bag><rdf:li>keyword 吾妻山</rdf:li></rdf:Bag>'
               '</dc:subject></rdf:Description></rdf:RDF></x:xmpmeta>\n'
               '<?xpacket end="w"?>').encode("utf-8")


@real
@pytest.mark.parametrize("cut", [420, 150])
def test_a044_tiff_with_a_cut_xmp_packet_is_an_error_and_kept(tmp_path, cut):
    w = _work(tmp_path, "cut")
    t = w / "DSC_0001 (2).tif"
    _tiff(t, 5, "", xmp=_P12_PACKET[:cut])                    # the packet cut short
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", w, "--mode", "0", "--workers", "1",
                   "--distance", "0", "--delete-source", "--delete-confirm-off", "--no-preflight")
    assert t.exists(), f"the TIFF was deleted behind a master without its XMP:\n{out[-3000:]}"
    assert rc != 0, out[-3000:]


@real
@pytest.mark.parametrize("variant", ["utf16le_bom", "utf8_bom"])
def test_a044_control_an_intact_packet_in_another_encoding_still_converts(tmp_path, variant):
    """F3-1/p12's controls: a UTF-16LE packet with a BOM ("Invalid XMP
    encoding marker", read in full) and a UTF-8 BOM before the packet are
    intact; their master carries the title and the TIFF is deleted."""
    w = _work(tmp_path, "enc_" + variant)
    t = w / "DSC_0001 (2).tif"
    text = _P12_PACKET.decode("utf-8")
    packet = (b"\xff\xfe" + text.replace("﻿", "").encode("utf-16-le")
              if variant == "utf16le_bom" else b"\xef\xbb\xbf" + _P12_PACKET)
    _tiff(t, 6, "", xmp=packet)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", w, "--mode", "0", "--workers", "1",
                   "--distance", "0", "--delete-source", "--delete-confirm-off", "--no-preflight")
    assert rc == 0, out[-3000:]
    assert not t.exists(), out[-3000:]
    r = subprocess.run(["exiftool", "-charset", "filename=utf8", "-s3", "-XMP-dc:Title",
                        "-@", "-"], input=str(w / "DSC_0001 (2).jxl").encode("utf-8"),
                       capture_output=True)
    assert "菜の花 title" in r.stdout.decode("utf-8", "replace"), r


# ================================= A-048: the encoder's reads of the extracted XMP
def test_a048_a_failed_relation_read_raises(tmp_path, monkeypatch):
    xmp = tmp_path / HOSTILE / "src_original.xmp"
    xmp.parent.mkdir(parents=True)
    xmp.write_text("<x/>", encoding="utf-8")

    def fake(lines, timeout=60):
        return subprocess.CompletedProcess(lines, 1, "", "Error: something")
    monkeypatch.setattr(enc, "_run_exiftool_argfile", fake)
    for fn in (enc.read_existing_relation, enc.read_existing_description,
               enc.read_existing_creator_tool):
        with pytest.raises(RuntimeError):
            fn(xmp)
    # exit 0, nothing printed: the XMP has no such tag, as before
    monkeypatch.setattr(enc, "_run_exiftool_argfile",
                        lambda lines, timeout=60: subprocess.CompletedProcess(lines, 0, "", ""))
    assert enc.read_existing_relation(xmp) == []
    assert enc.read_existing_description(xmp) == ""
    assert enc.read_existing_creator_tool(xmp) == ""


def test_a048_an_xmp_extraction_that_failed_is_not_no_xmp(tmp_path, monkeypatch):
    d = tmp_path / HOSTILE
    d.mkdir()
    monkeypatch.setattr(enc, "_run_exiftool_file", lambda path, timeout, text=True:
                        subprocess.CompletedProcess([], -1, b"", b"the kept-open ExifTool ended"))
    with pytest.raises(RuntimeError):
        enc.extract_xmp_original(d / "DSC_0001 (2).tif", d)
    monkeypatch.setattr(enc, "_run_exiftool_file", lambda path, timeout, text=True:
                        subprocess.CompletedProcess([], 1, b"", b"Warning: No writable tags "
                                                    b"set from x.tif\nError: Nothing to write"))
    assert enc.extract_xmp_original(d / "DSC_0001 (2).tif", d) is None


@real
def test_a048_conversion_fails_when_the_relation_read_fails(tmp_path, monkeypatch):
    w = _work(tmp_path, "a048")
    t = w / "DSC_0001 (2).tif"
    _tiff(t, 4, "写真 title")
    real_run = enc._run_exiftool_argfile

    def failing(lines, timeout=60):
        if list(lines[:2]) == ["-j", "-XMP-dc:Relation"] and str(lines[-1]).endswith(".xmp"):
            return subprocess.CompletedProcess(lines, 1, "", "Error: simulated read failure")
        return real_run(lines, timeout=timeout)

    monkeypatch.setattr(enc, "_run_exiftool_argfile", failing)
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setattr(sys, "argv", ["jxl_tiff_encoder.py", str(w), "--mode", "0",
                                      "--workers", "1", "--distance", "1", "--no-preflight"])
    try:
        code = enc.main()
    except SystemExit as e:
        code = e.code
    assert code not in (0, None)
    assert not (w / "DSC_0001 (2).jxl").exists()


# ========================================== A-047: the cautious ICC probe
def _srgb_icc() -> bytes:
    from PIL import ImageCms
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


@real
def test_a047_a_probe_that_cannot_write_caches_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(enc, "ICC_CACHE_DIR_OVERRIDE", tmp_path / "icc-cache")
    temp = tmp_path / HOSTILE / "temp"
    temp.mkdir(parents=True)
    monkeypatch.setattr(enc, "TEMP_DIR", str(temp))
    enc.setup_logger()
    real_run = enc._run_captured
    seen = {"probe_dirs": set(), "cjxl": 0}

    def cannot_write(cmd, timeout, *a, **k):
        if (os.path.basename(str(cmd[0])).lower().startswith("cjxl")
                and any("jxl_icc_test_" in str(x) for x in cmd)):
            seen["cjxl"] += 1
            seen["probe_dirs"].add(str(Path(cmd[2]).parent.parent))
            cmd = list(cmd)
            cmd[2] = str(tmp_path / "no such dir" / "test.jxl")   # cannot be written
        return real_run(cmd, timeout, *a, **k)

    monkeypatch.setattr(enc, "_run_captured", cannot_write)
    icc = _srgb_icc()
    src = tmp_path / HOSTILE / "DSC_0001 (2).tif"
    assert enc._cautious_should_embed_icc(icc, src, distance=1.0) is False
    assert not enc._load_icc_cache(), "a 'cannot tell' was cached"
    # TEMP_DIR, the setting, holds the probe's folder (A-047 b)
    assert {os.path.normcase(p) for p in seen["probe_dirs"]} == {os.path.normcase(str(temp))}
    # The next file of that profile tests again, and this time it can.
    monkeypatch.setattr(enc, "_run_captured", real_run)
    assert enc._cautious_should_embed_icc(icc, src, distance=1.0) is True
    cache = enc._load_icc_cache()
    assert len(cache) == 1 and next(iter(cache)).endswith(":t=4")


@real
def test_a047_control_a_profile_cjxl_refuses_is_still_a_cached_verdict(tmp_path, monkeypatch):
    monkeypatch.setattr(enc, "ICC_CACHE_DIR_OVERRIDE", tmp_path / "icc-cache")
    enc.setup_logger()
    real_run = enc._run_captured

    def refuses_the_profile(cmd, timeout, *a, **k):
        # cjxl "refuses" the PNG that carries the profile; the control PNG
        # (no iCCP) goes through the real cjxl.
        if (os.path.basename(str(cmd[0])).lower().startswith("cjxl")
                and str(cmd[1]).endswith("test.png")):
            return subprocess.CompletedProcess(cmd, 1, "", "JXL_FAILURE: profile refused")
        return real_run(cmd, timeout, *a, **k)

    monkeypatch.setattr(enc, "_run_captured", refuses_the_profile)
    src = tmp_path / HOSTILE / "DSC_0001 (2).tif"
    assert enc._cautious_should_embed_icc(_srgb_icc(), src, distance=1.0) is False
    cache = enc._load_icc_cache()
    assert len(cache) == 1 and next(iter(cache.values()))["embed"] is False


# ============================================ A-093: the version probe
@real
def test_a093_a_failed_version_probe_is_not_remembered(monkeypatch):
    common._tool_version.cache_clear()
    exe = "cjxl"                     # the name _jpeg_archive_flags asks about

    def too_late(cmd, *a, timeout=None, **k):
        raise subprocess.TimeoutExpired(cmd, timeout)

    with monkeypatch.context() as m:        # (a limit of a millionth of a second was met, now and then)
        m.setattr(subprocess, "run", too_late)
        first = common._tool_version(exe)
        first_flags = tr._jpeg_archive_flags()
    second = common._tool_version(exe)
    assert first is None and first_flags == []
    assert second is not None and second >= (0, 13, 0), second
    assert tr._jpeg_archive_flags() == ["--jpeg_reconstruction_lfs=0"]
    common._tool_version.cache_clear()


# ===================== the review of R2: a harmless warning BEFORE the XMP's
# ExifTool's JSON holds one "Warning" per file — the FIRST. A master whose
# EXIF gives a harmless one ("Invalid PrintIM header": many cameras; the Exif
# box comes before the XMP box) hid the "XMP format error" behind it, and the
# file was "answered, no marker" again for every reader. -G4 keeps them all
# ("Copy1:Warning", ...) and _plain_entry gives the plain names back.
def test_review_plain_entry_keeps_every_warning_and_the_plain_names():
    e = common._plain_entry({
        "SourceFile": "a.jxl", ":Relation": ["jxlphoto-src:1"], ":ImageWidth": 56,
        "Copy1:ImageWidth": 160, ":Warning": "Invalid PrintIM header",
        "Copy1:Warning": "XMP format error (no closing tag for x:xmpmet)",
        "Copy2:Warning": "[minor] Empty XMP"})
    assert e == {"SourceFile": "a.jxl", "Relation": ["jxlphoto-src:1"], "ImageWidth": 56,
                 "Warning": ["Invalid PrintIM header",
                             "XMP format error (no closing tag for x:xmpmet)",
                             "[minor] Empty XMP"]}
    assert common._batch_entry_unreadable(e).startswith("XMP format error")
    assert common._plain_entry(dict(e)) == e                       # a second call
    # a tag whose first copy is not the one asked for keeps the plain name
    assert common._plain_entry({"SourceFile": "b", "Copy1:Relation": "x"}) == {
        "SourceFile": "b", "Relation": "x"}
    # a stand-in's plain entry, and a harmless warning alone, are answers
    plain = {"SourceFile": "c", "Relation": "x", "Warning": "Invalid PrintIM header"}
    assert common._plain_entry(dict(plain)) == {**plain, "Warning": ["Invalid PrintIM header"]}
    assert common._batch_entry_unreadable(common._plain_entry(dict(plain))) is None
    assert common._batch_entry_unreadable(
        common._plain_entry({"SourceFile": "d", ":Error": "File format error"})) \
        == "File format error"
    assert "-G4" in common._batch_head(common._RELATION_BATCH_HEAD)
    assert "-G4" in common._SOURCE_TAG_ARGS and "-G4" in common._origin_read_args("x")


@pytest.mark.parametrize("text, hit", [
    ("Missing CDATA terminator", True),           # the XMP parser's other give-ups
    ("Warning: Missing comment terminator - a.jxl", True),
    ("Truncated PNG image", False),               # image data cut, like "JPEG format error"
    ("Warning: Truncated PNG IEND chunk - a.png", False),
    ("Truncated JUMD directory", True),
    (["Invalid PrintIM header", "Truncated PNG image"], False),
    (["Truncated PNG image", "XMP format error (no closing tag for x:xmpmet)"], True),
])
def test_review_the_helper_other_parser_give_ups_and_a_png_cut_in_its_image(text, hit):
    assert bool(common._exiftool_unreadable(text)) is hit


@real
@pytest.mark.parametrize("fmt, depth", [("png", "16"), ("png", "8"), ("jpeg", "8")])
def test_review_a_cut_export_is_still_replaced_with_a_warning(photos, tmp_path, fmt, depth):
    """The 261127 decision (e2e S2): under --overwrite a damaged export of
    THIS master is replaced, with a WARNING. "Truncated PNG image" as
    "unread" refused the PNG ("its provenance markers could not be read")
    while the JPEG was still replaced (the control here)."""
    src = _work(tmp_path, "cut_export", "in")
    out_dir = _work(tmp_path, "cut_export", "out")
    shutil.copy2(photos["A_jxl"], src / "A 写真 [1].jxl")
    args = ["jxl_jpeg_transcoder.py", src, out_dir, "--mode", "0", "--workers", "1",
            "--format", fmt, "--from-jxl"] + (["--bit-depth", depth] if fmt == "png" else [])
    rc, out = _run(tmp_path, *args)
    assert rc == 0, out[-3000:]
    export = next(p for p in out_dir.iterdir() if p.is_file())
    whole = export.read_bytes()
    cut = whole[:len(whole) - len(whole) // 4]       # in the image data: the XMP stays
    assert b"jxlphoto-src:" in cut
    export.write_bytes(cut)
    rc, out = _run(tmp_path, *args, "--overwrite")
    assert rc == 0, out[-3000:]
    assert f"replaced a damaged export: {export.name}" in out, out[-3000:]
    assert export.stat().st_size > len(cut)


@pytest.fixture(scope="module")
def printim(tmp_path_factory):
    """A TIFF whose EXIF gives ExifTool a harmless warning ("Invalid PrintIM
    header") and its master, which carries the same EXIF."""
    tmp = tmp_path_factory.mktemp("r2_printim")
    root = tmp / HOSTILE / "masters"
    root.mkdir(parents=True)
    tif = root / "P 写真 [3].tif"
    rng = np.random.default_rng(7)
    xmp = _xmp_packet("写真 P")
    junk = b"not a PrintIM block at all.."
    tifffile.imwrite(str(tif), rng.integers(0, 65535, (40, 56, 3), dtype=np.uint16),
                     photometric="rgb", extratags=[(700, 1, len(xmp), xmp, True),
                                                   (50341, 7, len(junk), junk, True)])
    rc, out = _run(tmp, "jxl_tiff_encoder.py", root, "--mode", "0", "--workers", "1",
                   "--distance", "1", "--no-preflight")
    assert rc == 0, out[-3000:]
    return {"tif": tif, "jxl": root / "P 写真 [3].jxl", "tmp": tmp}


@real
def test_review_a_harmless_warning_first_does_not_hide_the_unparsed_xmp(printim, tmp_path,
                                                                         monkeypatch):
    d = _work(tmp_path, "printim")
    good, bad = d / "good 写真 [p].jxl", d / "bad 写真 [p].jxl"
    bad_tif = d / "bad 写真 [p].tif"
    shutil.copy2(printim["jxl"], good)
    shutil.copy2(printim["jxl"], bad)
    shutil.copy2(printim["tif"], bad_tif)
    _break_xmp(bad)
    _break_xmp(bad_tif)
    old = os.path.getmtime(bad) - 60
    for p in (good, bad):
        os.utime(p, (old, old))
    for mod in (enc, dec, tr, rec):
        mod.setup_logger()
    # the premise: the master's FIRST warning is the harmless one
    r = subprocess.run(["exiftool", "-charset", "filename=utf8", "-j", "-Warning", "-@", "-"],
                       input=str(bad).encode("utf-8"), capture_output=True)
    assert json.loads(r.stdout)[0].get("Warning") == "Invalid PrintIM header", r
    paths = [good, bad, bad_tif]
    for from_files in (False, True):                 # the stubs (#676), then the files
        if from_files:
            monkeypatch.setattr(common, "_batch_on_stubs", lambda *a, **k: None)
        prov = common._read_source_markers_batch(enc, paths)
        assert prov[str(bad)].get("unread") is True, prov
        assert prov[str(bad_tif)].get("unread") is True, prov
        assert not prov[str(good)].get("unread") and prov[str(good)]["src"], prov
        params = rec._read_encode_params_batch([good, bad])
        assert params[str(bad)]["unread"] is True and params[str(good)]["unread"] is False
        assert params[str(good)]["params"]
        assert enc._read_encode_distance_batch([good, bad]) == {str(good): 1.0, str(bad): False}
    # the per-file readers
    tr._SOURCE_TAGS_CACHE.clear()
    with pytest.raises(RuntimeError, match="could not"):
        tr._read_creator_and_relation(bad)
    assert not tr._SOURCE_TAGS_CACHE
    _c, tokens = tr._read_creator_and_relation(good)
    assert any(t.startswith("jxlphoto-src:") for t in tokens)
    tr._ORIGIN_UNREAD.clear()
    try:
        assert tr._read_origin_inputs(bad)[0] is None
        assert tr._read_origin_inputs(bad_tif)[0] is None
        tokens, record = tr._read_origin_inputs(good)
        assert record and any(t.startswith("jxlphoto-origin:") for t in tokens)
    finally:
        tr._ORIGIN_UNREAD.clear()


@real
@pytest.mark.parametrize("broken", [True, False], ids=["broken_xmp", "control"])
def test_review_encoder_refuses_to_write_over_such_a_master(printim, photos, tmp_path, broken):
    """A-011 end to end with the harmless warning first: P's master, at A's
    name, with one byte of its XMP changed, is not written over."""
    w = _work(tmp_path, "enc_printim")
    shutil.copy2(photos["A_tif"], w / "A 写真 [1].tif")
    target = w / "A 写真 [1].jxl"
    shutil.copy2(printim["jxl"], target)
    if broken:
        _break_xmp(target)
    before = _md5(target)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", w, "--mode", "8", "--workers", "1",
                   "--distance", "1", "--overwrite", "--no-preflight")
    assert _md5(target) == before, f"P's master was written over:\n{out[-3000:]}"
    if broken:
        assert "could not be read" in out, out[-3000:]
