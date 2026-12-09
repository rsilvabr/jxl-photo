"""Round 124 (D-5, section 3.3 of plan 261207): the metadata check decides.

Every output is read back and compared with its source (_metadata_diff,
round 117). Since round 124 each difference gets one of three verdicts:

- declared (_MAY_CHANGE): what the route changes on purpose -- silent;
- reported (_REPORTED): what the route cannot carry -- one WARNING per file
  (">Metadata left out"), the source neither deleted nor replaced (every
  delete gate, the recompressor's in-place swap), counted in the summary
  line "Metadata: N file(s) with something left out, M with an unexpected
  difference" and in ##JXLSUM## (metadata_left_out, metadata_unexpected);
- unexpected: any other -- the file's error (no output under its final
  name, exit 1), its text never "round-trip verification" (photo-backup
  reads that phrase as JP-20's page check). An output a run finds already
  there (--delete-skipped) is checked as it is: its source kept, never the
  run's error.

Also here: D-12 (an ExifTool older than 12.71 adds its "mandatory" tags:
reported, never unexpected), M-3 of round 119's check (a maker note ExifTool
rebuilt passes only when it reads every value of the source's note in it),
round 121's N-3 (an XMP the transcoder had to copy by name: reported) and
dev23's R-2 (the encoder's gate reads the tag box's mark of EVERY page).

The gate tests plant a difference into the verifier's answer in the
script's own process (a launcher), on REAL cjxl, djxl and exiftool, in a
hostile folder. The planting launchers fail at 68d8683 (v2.31.1-dev23):
report mode, nothing kept, no error.
"""
import io
import json
import os
import re
import shutil
import subprocess
import struct
import sys
import zlib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_crossfix_r117_metadata_verifier import (  # noqa: E402
    A, HOSTILE, SCRIPTS, _TOOLS, S, _jpeg, _load, build_tiff, needs_tools)


def _c():
    return _load("jxl_recompressor")._common


# ================================================================ the verdicts
class _G:
    """A script namespace for the pure parts (_metadata_verdicts reads the
    run state through it)."""

    def __init__(self, version="13.59", by_name=()):
        self._EXIFTOOL_BATCH = {("version", "exiftool"): version}
        self._XMP_BY_NAME = set(os.path.normcase(str(p)) for p in by_name)
        self._METADATA_LEFT_OUT = {}
        self._METADATA_LEFT_OUT_FILES = set()
        self._METADATA_UNEXPECTED_FILES = set()
        self._g = self.__dict__                    # _script_get reads the namespace


def test_every_route_is_enforced_and_has_a_reported_table():
    c = _c()
    assert set(c._METADATA_ENFORCE) == set(c._MAY_CHANGE) == set(c._REPORTED)
    assert all(c._METADATA_ENFORCE.values())
    for route, rules in c._REPORTED.items():
        for (group, key), (reason, cond) in rules.items():
            assert reason and len(reason) > 20, (route, group, key)
            for one in (cond if isinstance(cond, tuple) else (cond,)):
                assert one in (None, "if_lost", "if_added", "if_unread", "if_old_exiftool",
                               "if_xmp_by_name", "if_later_page", "if_over_box_limit",
                               "if_source_exif_unread", "if_not_carried",
                               "if_xmp_by_name_unread", "if_exif_by_tag",
                               "if_exif_by_tag_unread", "if_origin_unread",
                               "if_note_unparsed", "if_icc_from_exif",
                               "if_note_not_printim"), \
                    (route, group, key, cond)


def test_a_difference_no_table_names_is_unexpected():
    c = _c()
    rep, bad = c._metadata_verdicts(_G(), "tiff->jxl",
                                    [(0, "ExifIFD", 33434, "changed", "1/250 -> 1/200")])
    assert not rep and bad and bad[0][2] == 33434


@pytest.mark.parametrize("version,expected", [("12.70", "reported"), ("13.59", "unexpected"),
                                              ("", "unexpected")])
def test_d12_a_mandatory_tag_added_is_reported_only_with_an_old_exiftool(version, expected):
    """The same tag added: reported below 12.71, unexpected with a current
    ExifTool or one whose version was not read (the strict verdict)."""
    c = _c()
    diffs = [(0, "ExifIFD", 40961, "added", "1 (type 3)")]
    rep, bad = c._metadata_verdicts(_G(version), "jpeg->jxl", diffs)
    assert (expected == "reported") == bool(rep) and (expected == "unexpected") == bool(bad)
    # never for a tag that is not one ExifTool calls mandatory, nor a change
    rep, bad = c._metadata_verdicts(_G("12.70"), "jpeg->jxl",
                                    [(0, "ExifIFD", 33434, "added", "x"),
                                     (0, "ExifIFD", 40961, "changed", "1 -> 65535")])
    assert not rep and len(bad) == 2


def test_d12_the_version_is_read_from_the_probe_and_said_once():
    c = _c()
    assert c._version_tuple("13.59") == (13, 59) and c._version_tuple("12.7") == (12, 7)
    assert c._version_tuple("") is None
    assert not c._exiftool_below_minimum(_G("13.59"))
    assert c._exiftool_below_minimum(_G("12.70"))
    assert not c._exiftool_below_minimum(_G("garbage"))


def test_n3_an_xmp_copied_by_name_is_reported_and_only_then(tmp_path):
    """Round 121's N-3: Canon DPP's exif: properties ExifTool cannot write as
    they are -- reported when the XMP went by name, unexpected otherwise."""
    c = _c()
    out = tmp_path / "o.jxl"
    diffs = [(0, "XMP-exif", "XMP-exif:Artist", "lost", "me"),
             (0, "XMP-exif", "XMP-exif:DateTimeOriginal", "changed", "a -> b")]
    for route in ("jpeg->jxl", "png->jxl", "jxl->jpeg", "jxl->png",
                  "jxl->jpeg:derived", "jxl->png:derived"):
        rep, bad = c._metadata_verdicts(_G(by_name=[out]), route, diffs, out)
        assert len(rep) == 2 and not bad, route
        rep, bad = c._metadata_verdicts(_G(), route, diffs, out)
        assert not rep and len(bad) == 2, route
    # a route that never copies XMP by name has no such rule
    rep, bad = c._metadata_verdicts(_G(by_name=[out]), "tiff->jxl", diffs, out)
    assert not rep and len(bad) == 2


def test_the_check_raises_for_unexpected_and_holds_for_reported(monkeypatch, tmp_path):
    c = _c()
    import logging
    g = _G()
    g.logger = logging.getLogger("r124test")
    src, dst = tmp_path / "s.jpg", tmp_path / "d.jxl"
    monkeypatch.setattr(c, "_metadata_diff", lambda *a, **k: [
        ("ExifIFD", 33434, "changed", "1/250 -> 1/200")])
    with pytest.raises(c._MetadataMismatch) as e:
        c._metadata_check(g, src, dst, "jpeg->jxl")
    assert "round-trip verification" not in str(e.value)
    assert "unexpected difference" in str(e.value)
    assert c._metadata_summary_keys(g) == {"metadata_left_out": 0, "metadata_unexpected": 1}
    monkeypatch.setattr(c, "_metadata_diff", lambda *a, **k: [
        ("XMP-test", "XMP-test:Planted", "lost", "x")])
    monkeypatch.setitem(c._REPORTED["jpeg->jxl"], ("XMP-test", "XMP-test:Planted"),
                        ("planted for the test: a field the route cannot carry", "if_lost"))
    c._metadata_check(g, src, dst, "jpeg->jxl")
    assert c._metadata_keep_reason(g, src)
    assert c._metadata_summary_keys(g) == {"metadata_left_out": 1, "metadata_unexpected": 1}
    # the same key CHANGED (not lost) is still unexpected
    monkeypatch.setattr(c, "_metadata_diff", lambda *a, **k: [
        ("XMP-test", "XMP-test:Planted", "changed", "a -> b")])
    with pytest.raises(c._MetadataMismatch):
        c._metadata_check(g, tmp_path / "s2.jpg", tmp_path / "d2.jxl", "jpeg->jxl")


def test_a_check_that_cannot_run_is_the_file_s_error(monkeypatch, tmp_path):
    c = _c()
    import logging
    g = _G()
    g.logger = logging.getLogger("r124test")

    def boom(*a, **k):
        raise OSError("held by another program")
    monkeypatch.setattr(c, "_metadata_diff", boom)
    with pytest.raises(c._MetadataMismatch) as e:
        c._metadata_check(g, tmp_path / "s.tif", tmp_path / "d.jxl", "tiff->jxl")
    assert "could not run" in str(e.value)
    # the judge of an existing output never raises: "unexpected"
    assert c._metadata_judge(g, tmp_path / "s.tif", tmp_path / "d.jxl",
                             "tiff->jxl")[0] == "unexpected"


# ================================================================ M-3 (round 119)
_NOTE = {"MakerNotes:Nikon:Quality": "FINE", "MakerNotes:Nikon:WhiteBalance": "AUTO",
         "MakerNotes:Nikon:ISO": "200", "MakerNotes:Nikon:PreviewImageStart": "1000",
         "MakerNotes:Nikon:PreviewImageLength": "5000",
         "MakerNotes:Nikon:PreviewImage": "(Binary data 5000 bytes)",
         "MakerNotes:Nikon:ContrastCurve": "(Binary data 578 bytes)"}


def test_m3_a_rebuilt_note_passes_when_every_value_is_read():
    c = _c()
    dst = {k: v for k, v in _NOTE.items()
           if not k.endswith(("PreviewImage", "ContrastCurve"))}
    dst["MakerNotes:Nikon:PreviewImageStart"] = "2000"          # moved: an offset
    dst["MakerNotes:Nikon:PreviewImageLength"] = "0"            # a preview not carried
    dst["MakerNotes:Panasonic:DataDump"] = "(Binary data)"      # what a rebuild adds
    assert c._maker_note_reading_problem(_NOTE, dst) is None


@pytest.mark.parametrize("cut", [1, 2])
def test_m3_a_note_that_lost_values_is_a_problem(cut):
    """The checker's plants: 17 -> 2 and 17 -> 8 entries (E990), 41 -> 2
    (Canon), 90 -> 2 (Pentax): any value of the source's note the output no
    longer has, but a preview, its offset and size, or Nikon's curve."""
    c = _c()
    dst = dict(_NOTE)
    for k in ["MakerNotes:Nikon:Quality", "MakerNotes:Nikon:ISO"][:cut]:
        del dst[k]
    why = c._maker_note_reading_problem(_NOTE, dst)
    assert why and "no longer reads" in why and "Quality" in why


def test_m3_a_value_changed_and_a_note_read_nowhere_are_problems():
    c = _c()
    assert "other values" in c._maker_note_reading_problem(
        _NOTE, {**_NOTE, "MakerNotes:Nikon:ISO": "400"})
    assert "none of" in c._maker_note_reading_problem(_NOTE, {})
    # Sony's note zeroed (the checker's plant): ExifTool reads nothing of the
    # source's note, its bytes differ -- nothing tells a rebuild from damage
    assert "nothing tells" in c._maker_note_reading_problem({}, {})


def test_m3_the_same_bytes_exiftool_does_not_parse_are_no_problem():
    """A SilverFast 'LSI1' note: ExifTool reads nothing of it, its offsets
    cannot be found, and the decoder's TIFF holds the same bytes (7 real
    scans): no problem -- other bytes still are, and a note read on one side
    only still is."""
    c = _c()
    assert c._maker_note_reading_problem({}, {}, same_bytes=True) is None
    assert "nothing tells" in c._maker_note_reading_problem({}, {}, same_bytes=False)
    assert "none of" in c._maker_note_reading_problem(_NOTE, {}, same_bytes=True)
    dec = _load("jxl_tiff_decoder")
    src = Path(dec.__file__).read_text(encoding="utf-8")
    assert "_maker_note_readings_problem(jxl, tiff_path, same_bytes=same)" in src


def test_m3_the_decoder_and_the_verifier_share_the_rule():
    dec = _load("jxl_tiff_decoder")
    assert dec._MAKER_NOTE_PREVIEW_SIZES is dec._common._MAKER_NOTE_PREVIEW_SIZES
    src = Path(dec.__file__).read_text(encoding="utf-8")
    body = src[src.index("def _maker_note_readings_problem"):]
    body = body[:body.index("\ndef ")]
    assert "_common._maker_note_reading_problem(" in body


# ================================================================ the gates
_LAUNCHER = r'''
import importlib.util, sys
from pathlib import Path
scripts, script, mode, route = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
sys.path.insert(0, scripts)
import jxl_photo_common as C
orig = C._metadata_diff

def planted(g, src, dst, r, sp=0, dp=0):
    out = list(orig(g, src, dst, r, sp, dp))
    if r == route and mode != "none":
        out.append(("XMP-test", "XMP-test:Planted", "lost", "planted"))
    return out

C._metadata_diff = planted
if mode == "reported":
    C._REPORTED[route][("XMP-test", "XMP-test:Planted")] = (
        "planted for the test: a field the route cannot carry", "if_lost")
spec = importlib.util.spec_from_file_location(script[:-3], str(Path(scripts) / script))
m = importlib.util.module_from_spec(spec)
sys.modules[script[:-3]] = m
spec.loader.exec_module(m)
sys.argv = [script] + sys.argv[5:]
m.main()
'''


def _run_planted(tmp, script, mode, route, *args):
    launcher = tmp / "launch_r124.py"
    launcher.write_text(_LAUNCHER, encoding="utf-8")
    (tmp / "appdata").mkdir(exist_ok=True)
    env = {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "",
           "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
           "APPDATA": str(tmp / "appdata")}
    r = subprocess.run([sys.executable, str(launcher), str(SCRIPTS), script, mode, route]
                       + [str(a) for a in args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900, env=env,
                       stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def _summary(log):
    m = re.search(r"##JXLSUM##\s*(\{.*\})", log)
    return json.loads(m.group(1)) if m else {}


def _flat(log):
    return " ".join(log.split())


def _check_verdict(mode, rc, log, source, output_exists):
    flat = _flat(log)
    if mode == "none":
        assert rc == 0, log[-3000:]
        assert not source.exists(), log[-3000:]
        assert "Metadata:" not in flat
        return
    assert source.exists(), log[-3000:]
    s = _summary(log)
    if mode == "reported":
        assert rc == 0, log[-3000:]
        assert output_exists, log[-3000:]
        assert ">Metadata left out" in flat and "the source is kept" in flat, log[-3000:]
        assert "Metadata: 1 file(s) with something left out, 0 with an unexpected" in flat
        assert s.get("metadata_left_out") == 1 and s.get("metadata_unexpected") == 0, s
    else:
        assert rc == 1, log[-3000:]
        assert not output_exists, log[-3000:]
        assert "unexpected difference(s) from the source" in flat, log[-3000:]
        assert "round-trip verification" not in flat
        assert "with an unexpected difference" in flat
        assert s.get("metadata_unexpected") == 1, s


@pytest.fixture
def hostile(tmp_path):
    if not all(shutil.which(t) for t in _TOOLS):
        pytest.skip("needs cjxl, djxl, exiftool")
    d = tmp_path / HOSTILE / ("長い名前のフォルダ " * 6).strip()
    d.mkdir(parents=True)
    return d


def _tiff(folder, name="写 [p] (1).tif"):
    return build_tiff(folder / name, [dict(ifd={271: A("TestCam"), 272: A("Model X")},
                                           exif={36867: A("2025:02:28 10:11:12")})])


@needs_tools
@pytest.mark.parametrize("mode", ["none", "reported", "unexpected"])
def test_the_encoder_s_gate(tmp_path, hostile, mode):
    t = _tiff(hostile)
    rc, log = _run_planted(tmp_path, "jxl_tiff_encoder.py", mode, "tiff->jxl", hostile,
                           "--mode", "1", "--distance", "0", "--effort", "1",
                           "--no-preflight", "--delete-source", "--delete-confirm-off",
                           "--summary-json")
    _check_verdict(mode, rc, log, t, (hostile / "converted_jxl" / (t.stem + ".jxl")).exists())
    if mode == "reported":
        assert "KEEP source (its JXL leaves metadata out" in _flat(log)


@needs_tools
@pytest.mark.parametrize("mode", ["reported", "unexpected"])
def test_the_encoder_s_gate_judges_an_existing_master(tmp_path, hostile, mode):
    """--delete-skipped: the master an earlier run wrote is checked as it is;
    a difference keeps the TIFF, never the run's error (exit 0)."""
    t = _tiff(hostile)
    rc, log = _run_planted(tmp_path, "jxl_tiff_encoder.py", "none", "tiff->jxl", hostile,
                           "--mode", "1", "--distance", "0", "--effort", "1",
                           "--no-preflight")
    assert rc == 0, log[-3000:]
    rc, log = _run_planted(tmp_path, "jxl_tiff_encoder.py", mode, "tiff->jxl", hostile,
                           "--mode", "1", "--distance", "0", "--effort", "1",
                           "--no-preflight", "--delete-source", "--delete-skipped",
                           "--delete-confirm-off", "--summary-json")
    assert rc == 0, log[-3000:]
    assert t.exists(), log[-3000:]
    flat = _flat(log)
    assert "KEEP source (its existing output" in flat and f"metadata {mode.replace('reported', 'left out')}" in flat, log[-3000:]
    key = "metadata_left_out" if mode == "reported" else "metadata_unexpected"
    assert _summary(log).get(key) == 1


@pytest.fixture
def master(tmp_path, hostile):
    """A master JXL (lossless) of a small TIFF, written without a plant."""
    t = _tiff(hostile)
    rc, log = _run_planted(tmp_path, "jxl_tiff_encoder.py", "none", "tiff->jxl", hostile,
                           "--mode", "1", "--distance", "0", "--effort", "1",
                           "--no-preflight")
    assert rc == 0, log[-3000:]
    j = hostile / "converted_jxl" / (t.stem + ".jxl")
    assert j.exists()
    return j


@needs_tools
@pytest.mark.parametrize("mode", ["none", "reported", "unexpected"])
def test_the_decoder_s_gate(tmp_path, master, mode):
    out = master.parent / "back [t]"
    rc, log = _run_planted(tmp_path, "jxl_tiff_decoder.py", mode, "jxl->tiff", master.parent,
                           out, "--mode", "0", "--workers", "1", "--no-preview",
                           "--delete-source", "--delete-confirm-off", "--summary-json")
    _check_verdict(mode, rc, log, master, (out / (master.stem + ".tif")).exists())


@needs_tools
@pytest.mark.parametrize("mode", ["none", "reported", "unexpected"])
def test_the_recompressor_in_place(tmp_path, master, mode):
    """In place: replacing the source is deleting it -- a reported verdict
    holds the source as it is (REPLACE HELD), an unexpected one is the
    file's error; nothing replaced."""
    before = master.read_bytes()
    rc, log = _run_planted(tmp_path, "jxl_recompressor.py", mode, "jxl->jxl", master.parent,
                           "--mode", "8", "--distance", "0", "--effort", "1",
                           "--workers", "1", "--on-downgrade", "convert",
                           "--on-regeneration", "convert", "--on-unknown", "convert", "--on-scan", "convert",
                           "--no-keep-smaller", "--delete-confirm-off", "--no-preflight",
                           "--summary-json")
    flat = _flat(log)
    if mode == "none":
        assert rc == 0 and master.read_bytes() != before, log[-3000:]
        return
    assert master.read_bytes() == before, log[-3000:]
    assert not list(master.parent.glob("*.tmp")), log[-3000:]
    if mode == "reported":
        assert rc == 0, log[-3000:]
        assert "REPLACE HELD, source kept" in flat and ">Metadata left out" in flat
        assert _summary(log).get("metadata_left_out") == 1
    else:
        assert rc == 1, log[-3000:]
        assert "unexpected difference(s)" in flat and "round-trip verification" not in flat


@needs_tools
@pytest.mark.parametrize("mode", ["none", "reported", "unexpected"])
def test_the_recompressor_s_delete_gate(tmp_path, master, mode):
    out = master.parent / "small [s]"
    rc, log = _run_planted(tmp_path, "jxl_recompressor.py", mode, "jxl->jxl", master.parent,
                           out, "--mode", "0", "--distance", "0", "--effort", "1",
                           "--workers", "1", "--on-downgrade", "convert",
                           "--on-regeneration", "convert", "--on-unknown", "convert", "--on-scan", "convert",
                           "--no-keep-smaller", "--delete-source", "--delete-confirm-off",
                           "--no-preflight", "--summary-json")
    _check_verdict(mode, rc, log, master, (out / master.name).exists())


def _jpegs(folder):
    from PIL import Image
    exif = Image.Exif()
    exif[0x010F] = "TestCam"
    exif[0x0110] = "Model J"
    return _jpeg(folder / "写 [j] (1).jpg", exif=exif.tobytes())


@needs_tools
@pytest.mark.parametrize("mode", ["none", "reported", "unexpected"])
def test_the_transcoder_s_gate(tmp_path, hostile, mode):
    j = _jpegs(hostile)
    rc, log = _run_planted(tmp_path, "jxl_jpeg_transcoder.py", mode, "jpeg->jxl", hostile,
                           "--mode", "1", "--force-convert", "--distance", "1",
                           "--workers", "1", "--delete-source", "--delete-confirm-off",
                           "--summary-json")
    _check_verdict(mode, rc, log, j, (hostile / "converted_jxl" / (j.stem + ".jxl")).exists())


@needs_tools
@pytest.mark.parametrize("mode", ["reported", "unexpected"])
def test_the_transcoder_s_gate_judges_an_existing_jxl(tmp_path, hostile, mode):
    j = _jpegs(hostile)
    rc, log = _run_planted(tmp_path, "jxl_jpeg_transcoder.py", "none", "jpeg->jxl", hostile,
                           "--mode", "1", "--force-convert", "--distance", "1",
                           "--workers", "1")
    assert rc == 0, log[-3000:]
    rc, log = _run_planted(tmp_path, "jxl_jpeg_transcoder.py", mode, "jpeg->jxl", hostile,
                           "--mode", "1", "--force-convert", "--distance", "1",
                           "--workers", "1", "--delete-source", "--delete-skipped",
                           "--delete-confirm-off")
    assert j.exists(), log[-3000:]
    assert "KEEP (the existing" in _flat(log) and "metadata" in _flat(log), log[-3000:]


@needs_tools
@pytest.mark.parametrize("mode", ["reported", "unexpected"])
def test_the_transcoder_s_auto_mode(tmp_path, hostile, mode):
    """Auto mode's convert group goes through the same gate."""
    from PIL import Image
    p = hostile / "写 [p] (1).png"
    Image.new("RGB", (48, 32), (40, 90, 160)).save(p)
    rc, log = _run_planted(tmp_path, "jxl_jpeg_transcoder.py", mode, "png->jxl", hostile,
                           "--mode", "1", "--workers", "1", "--delete-source",
                           "--delete-confirm-off")
    assert p.exists(), log[-3000:]
    if mode == "unexpected":
        assert rc == 1 and "unexpected difference(s)" in _flat(log), log[-3000:]
    else:
        assert ">Metadata left out" in _flat(log), log[-3000:]


@needs_tools
def test_the_decoder_s_metadata_error_is_not_jp20_s_wording(tmp_path, master):
    rc, log = _run_planted(tmp_path, "jxl_tiff_decoder.py", "unexpected", "jxl->tiff",
                           master.parent, master.parent / "o", "--mode", "0", "--workers", "1",
                           "--no-preview")
    errors = [ln for ln in log.splitlines() if "ERROR" in ln]
    assert errors and not any("round-trip verification" in ln for ln in errors), log[-3000:]


# ================================================================ R-2 (dev23)
def test_r2_the_encoder_s_gate_reads_the_mark_of_every_page():
    """_tag_box_keep_reason asks _tagbox_mark_problem of the JXL of EVERY
    page, also a page whose TIFF page has no large tag."""
    enc = _load("jxl_tiff_encoder")
    src = Path(enc.__file__).read_text(encoding="utf-8")
    body = src[src.index("def _tag_box_keep_reason"):]
    body = body[:body.index("\ndef ")]
    assert "for r in sorted(tiff_results" in body and "_tagbox_mark_problem(r[2])" in body


@needs_tools
def test_r2_a_page_without_large_tags_whose_mark_disagrees_keeps_the_tiff(tmp_path, hostile):
    """A two-page TIFF without large tags; page 1's master gets a tag-box mark
    with no box (another program's edit): the --delete-skipped run keeps the
    TIFF. Before: only the pages WITH large tags were read."""
    t = build_tiff(hostile / "two [p].tif", [dict(ifd={271: A("Cam")}), dict(ifd={271: A("Cam")})])
    rc, log = _run_planted(tmp_path, "jxl_tiff_encoder.py", "none", "tiff->jxl", hostile,
                           "--mode", "1", "--distance", "0", "--effort", "1",
                           "--no-preflight", "--multipage-mode", "split")
    assert rc == 0, log[-3000:]
    pages = sorted((hostile / "converted_jxl").glob("*.jxl"))
    assert len(pages) == 2, pages
    page1 = [p for p in pages if p.stem != t.stem][0]
    c = _c()
    enc = _load("jxl_tiff_encoder")
    r = enc._run_exiftool_argfile(["-overwrite_original",
                                   f"-XMP-dc:Relation+={c.TAGBOX_PREFIX}{'0' * 64}", str(page1)],
                                  timeout=120)
    assert r.returncode == 0, r.stderr
    rc, log = _run_planted(tmp_path, "jxl_tiff_encoder.py", "none", "tiff->jxl", hostile,
                           "--mode", "1", "--distance", "0", "--effort", "1",
                           "--no-preflight", "--multipage-mode", "split", "--delete-source",
                           "--delete-skipped", "--delete-confirm-off")
    assert t.exists(), log[-3000:]
    assert ("KEEP source (the JXL of page 1: its tag box and its mark do not agree: its "
            "mark jxlphoto-tagbox:... names a tag box the file does not hold"
            in _flat(log)), log[-3000:]


# ================================================================ what the real files showed
# Each rule below was found on the owner's real files (E:\TESTE, the
# measurement of the round); each test also proves the SAME key still shows
# when it changes for another reason.
def _xmp_bytes(value):
    return ('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
            'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            '<rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/"'
            ' xmlns:acme="http://example.com/acme/1.0/"'
            f' acme:Roll="{value}"/></rdf:RDF></x:xmpmeta>').encode("utf-8")


def _two_pages(path, page0_xmp, page1_xmp=None):
    p0 = {271: A("Cam")}
    if page0_xmp is not None:
        p0[700] = (1, len(page0_xmp), page0_xmp)
    p1 = {271: A("Cam")}
    if page1_xmp is not None:
        p1[700] = (1, len(page1_xmp), page1_xmp)
    return build_tiff(path, [dict(ifd=p0), dict(ifd=p1, w=32, h=24)])


def _diff(src, dst, route, sp=0, dp=0):
    m = _load("jxl_recompressor")
    return m._common._metadata_diff(m._G, str(src), str(dst), route, sp, dp)


@needs_tools
def test_a_later_page_without_xmp_of_its_own_reads_as_page_0(tmp_path):
    """The encoder gives a page with no XMP packet of its own the file's
    (page 0's), and the decoder writes the file's XMP on page 0 only: a
    later page is compared with page 0's packet (SilverFast's and the
    rescans' thumbnail and IR pages: 60-111 XMP keys "added" per page)."""
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    a = _two_pages(d / "a.tif", _xmp_bytes("12"))
    b = _two_pages(d / "b.tif", _xmp_bytes("12"))
    assert _diff(a, b, "tiff->tiff", 1, 1) == []
    # page 0's packet changed: page 1 (which has none) shows it too
    c = _two_pages(d / "c.tif", _xmp_bytes("13"))
    got = _diff(a, c, "tiff->tiff", 1, 1)
    assert any(x[1].endswith("Roll") and x[2] == "changed" for x in got), got
    # a page with a packet of its own is compared as it is
    own = _two_pages(d / "own.tif", _xmp_bytes("12"), _xmp_bytes("99"))
    got = _diff(own, b, "tiff->tiff", 1, 1)
    assert any(x[1].endswith("Roll") for x in got), got


@needs_tools
def test_the_history_of_a_later_decoded_page_is_page_0_s(tmp_path):
    """jxl->tiff: the later page's own History entry has no place in the
    TIFF's one XMP packet: declared only when the TIFF page has no packet of
    its own (if_page0_xmp); the same History changed on page 0 still shows."""
    c = _c()
    rule = c._MAY_CHANGE["jxl->tiff"][("XMP-xmpMM", "XMP-xmpMM:History")]
    assert rule[1] == "if_page0_xmp" and "page 0" in rule[0]
    src = Path(c.__file__).read_text(encoding="utf-8")
    assert '"if_page0_xmp": "dst" in xmp_from0' in src
    # page 0 has no such allowance: the decoder's own History must start with
    # the JXL's (test_crossfix_r117's findings) -- the rule's condition is
    # False there (xmp_from0 holds a side only for a page >= 1).
    assert "if not page or" in src[src.index("xmp_tags, xmp_from0"):][:900]


def test_a_later_page_s_own_xmp_lost_in_the_tiff_is_reported():
    c = _c()
    diffs = [(2, "XMP-acme", "XMP-acme:Roll", "lost", "12")]
    rep, bad = c._metadata_verdicts(_G(), "jxl->tiff", diffs)
    assert rep and not bad
    rep, bad = c._metadata_verdicts(_G(), "jxl->tiff", [(0,) + diffs[0][1:]])
    assert bad and not rep                      # page 0: unexpected


@needs_tools
def test_a_grey_page_inherits_no_rgb_profile(tmp_path):
    """A scanner's IR page (grey, no profile of its own) after an RGB page
    with one: the encoder writes it without a profile (icc:inherited for the
    decoder) -- measured on SilverFast's scans ("profile changed")."""
    d = tmp_path / HOSTILE / "in"
    d.mkdir(parents=True)
    icc = (Path(os.environ.get("SystemRoot", r"C:\Windows"))
           / "System32" / "spool" / "drivers" / "color" / "sRGB Color Space Profile.icm")
    if not icc.is_file():
        pytest.skip("no sRGB profile")
    prof = icc.read_bytes()
    t = build_tiff(d / "scan [ir] (1).tif", [
        dict(ifd={271: A("Scanner"), 34675: (7, len(prof), prof)}),
        dict(ifd={271: A("Scanner")}, bits=16, spp=1)])
    rc, log = _run_planted(tmp_path, "jxl_tiff_encoder.py", "none", "tiff->jxl", d,
                           "--mode", "1", "--distance", "0", "--effort", "1",
                           "--no-preflight", "--multipage-mode", "split")
    assert rc == 0, log[-3000:]
    jx = sorted((d / "converted_jxl").glob("*.jxl"))
    page1 = [j for j in jx if j.stem != t.stem]
    assert len(page1) == 1
    assert _diff(t, page1[0], "tiff->jxl", 1, 0) == []
    assert "unexpected" not in log


def test_libjxl_s_profile_of_an_encoding_is_that_encoding(tmp_path):
    """djxl's export carries libjxl's own profile (CMM 'jxl ') of a JXL whose
    colour is an encoding (no ICC blob): the same colour, read back from its
    description; any other profile, or one naming another encoding, is not."""
    c = _c()
    if not shutil.which("cjxl") or not shutil.which("djxl"):
        pytest.skip("needs cjxl, djxl")
    from PIL import Image
    out = {}
    for mode in ("RGB", "L"):
        png = tmp_path / f"{mode}.png"
        Image.new(mode, (16, 16), 90).save(png)
        j = tmp_path / f"{mode}.jxl"
        assert subprocess.run(["cjxl", str(png), str(j), "-d", "1"],
                              capture_output=True).returncode == 0
        prof = tmp_path / f"{mode}.icc"
        assert subprocess.run(["djxl", str(j), str(tmp_path / f"{mode}_o.png"),
                               f"--icc_out={prof}"], capture_output=True).returncode == 0
        out[mode] = (j, prof.read_bytes())
        assert c._libjxl_profile_colour(out[mode][1]) == c._header_fields(j)["colour"]
    assert c._libjxl_profile_colour(out["RGB"][1]) != c._libjxl_profile_colour(out["L"][1])
    pil = __import__("PIL.ImageCms", fromlist=["x"])
    srgb = pil.ImageCmsProfile(pil.createProfile("sRGB")).tobytes()
    assert c._libjxl_profile_colour(srgb) == c._JXL_SRGB_COLOUR   # the toolkit's own sRGB
    win = (Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "spool" / "drivers"
           / "color" / "sRGB Color Space Profile.icm")
    if win.is_file():
        assert c._libjxl_profile_colour(win.read_bytes()) is None
    # the verifier: the encoding against libjxl's profile of ANOTHER encoding
    seen = []
    c._codestream_icc_diff(out["RGB"][0], tmp_path / "x.jpg", "codestream", out["L"][1],
                           lambda *a: seen.append(a))
    assert seen and seen[0][2] == "changed"
    seen.clear()
    c._codestream_icc_diff(out["RGB"][0], tmp_path / "x.jpg", "codestream", out["RGB"][1],
                           lambda *a: seen.append(a))
    assert not seen


def test_the_gain_map_xmp_removed_is_declared_only_when_lost():
    """#645: the transcoder removes the XMP that announces a gain map (a
    phone's master keeps it from its TIFF; measured on Xiaomi exports)."""
    c = _c()
    for route in ("jpeg->jxl", "png->jxl", "jxl->jpeg", "jxl->png", "jxl->jpeg:derived",
                  "jxl->png:derived"):
        for key in (("XMP-hdrgm", "*"), ("XMP-GContainer", "*"),
                    ("XMP-GCamera", "XMP-GCamera:MotionPhoto")):
            assert c._MAY_CHANGE[route][key][1] == "if_lost", (route, key)
    for route in ("tiff->jxl", "jxl->tiff", "jxl->jxl"):
        assert ("XMP-hdrgm", "*") not in c._MAY_CHANGE[route]
    tr = _load("jxl_jpeg_transcoder")
    assert tr._GAIN_MAP_XMP_REMOVAL == ["-XMP-hdrgm:all=", "-XMP-GContainer:all="]
    assert {f"-XMP-GCamera:{k.split(':')[1]}=" for g, k in c._CONVERT_XMP_MAY_CHANGE
            if g == "XMP-GCamera"} == set(tr._MOTION_PHOTO_XMP_REMOVAL)


@needs_tools
def test_the_gain_map_xmp_changed_still_shows(tmp_path):
    c = _c()
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    a, b = _jpeg(d / "a.jpg"), _jpeg(d / "b.jpg")
    enc = _load("jxl_tiff_encoder")
    for f, v in ((a, "1.0"), (b, "2.0")):
        r = enc._run_exiftool_argfile(["-overwrite_original", f"-XMP-hdrgm:Version={v}",
                                       str(f)], timeout=120)
        assert r.returncode == 0, r.stderr
    got = [x for x in _diff(a, b, "jpeg->jpeg") if x[0] == "XMP-hdrgm"]
    assert got and got[0][2] == "changed"
    # and the route's own allowance does not cover it
    assert c._MAY_CHANGE["jxl->jpeg"][("XMP-hdrgm", "*")][1] == "if_lost"


def test_tags_over_the_box_limit_are_reported_and_only_those(tmp_path, monkeypatch):
    """A page with a private tag over PRIVATE_TAG_BOX_MAX_BYTES keeps none of
    them (round 123): reported (a scanner's 230 MB tag 51169, measured); the
    same tag lost from a page with every tag under the limit: unexpected."""
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    a = build_tiff(d / "a.tif", [dict(ifd={271: A("Cam"), 51168: (1, 64, bytes(64)),
                                            51169: (1, 300, bytes(range(256)) + bytes(44))})])
    b = build_tiff(d / "b.tif", [dict(ifd={271: A("Cam")})])
    enc = _load("jxl_tiff_encoder")
    c = enc._common
    for limit, want in ((100, "reported"), (10_000, "unexpected")):
        monkeypatch.setattr(enc, "PRIVATE_TAG_BOX_MAX_BYTES", limit)
        diffs = [x for x in c._metadata_diff(enc._G, a, b, "tiff->tiff") if x[0] == "tifftag"]
        assert {x[1] for x in diffs} == {"51168", "51169"}, diffs
        rep, bad = c._metadata_verdicts(enc._G, "tiff->jxl", [(0,) + tuple(x) for x in diffs])
        assert (len(rep), len(bad)) == ((2, 0) if want == "reported" else (0, 2))


# ---------------------------------------------- the JPEG and PNG routes (E:\TESTE)
def _iim(*records):
    return b"".join(b"\x1c\x02" + bytes([ds]) + struct.pack(">H", len(v)) + v
                    for ds, v in records)


def _app13(iim):
    body = b"8BIM\x04\x04\x00\x00" + struct.pack(">I", len(iim)) + iim
    return b"Photoshop 3.0\x00" + body + (b"\x00" if len(iim) % 2 else b"")


def _transcode(tmp, folder, *args):
    rc, log = _run_planted(tmp, "jxl_jpeg_transcoder.py", "none", "jpeg->jxl", folder,
                           "--mode", "1", *args)
    assert rc == 0, log[-3000:]
    return log


@needs_tools
def test_a_jpeg_s_iptc_record_rides_whole_as_its_token(tmp_path, hostile):
    """jpeg->jxl: the JPEG's IIM rides as the 33723 token (round 121), so
    its fields with no XMP twin (TimeCreated, DigitalCreationDate) are
    carried -- measured on 7 real JPEGs ("IPTC:TimeCreated lost"). Another
    record against the same JXL still shows them lost."""
    rec = _iim((60, b"143219+0900"), (62, b"20161113"))
    j = _jpeg(hostile / "a [iptc].jpg", segments=[(0xED, _app13(rec))])
    _transcode(tmp_path, hostile, "--force-convert", "--distance", "1", "--from-jpeg")
    jx = hostile / "converted_jxl" / "a [iptc].jxl"
    assert not [x for x in _diff(j, jx, "jpeg->jxl") if x[0] == "IPTC"]
    other = _jpeg(tmp_path / "other.jpg",
                  segments=[(0xED, _app13(_iim((60, b"101010+0000"), (62, b"20200101"))))])
    got = {x[1] for x in _diff(other, jx, "jpeg->jxl") if x[0] == "IPTC"}
    assert {"IPTC:TimeCreated", "IPTC:DigitalCreationDate"} <= got, got


def _exif_block(entries, bo="<"):
    """A TIFF-header EXIF block: IFD0 with `entries` [(tag, type, count,
    value bytes)], values after the directory."""
    n = len(entries)
    head = (b"II*\x00" if bo == "<" else b"MM\x00*") + struct.pack(bo + "I", 8)
    data_at = 8 + 2 + 12 * n + 4
    ifd, data = struct.pack(bo + "H", n), b""
    for tag, typ, count, val in entries:
        if len(val) <= 4:
            ifd += struct.pack(bo + "HHI", tag, typ, count) + val.ljust(4, b"\x00")
        else:
            ifd += struct.pack(bo + "HHII", tag, typ, count, data_at + len(data))
            data += val + (b"\x00" if len(val) % 2 else b"")
    return head + ifd + b"\x00\x00\x00\x00" + data


@needs_tools
def test_an_iptc_record_only_in_the_exif_is_read_as_the_file_s(tmp_path, hostile):
    """A JPEG with no APP13 whose EXIF IFD0 holds 33723: ExifTool names it
    IPTC2 there and IPTC in the JXL holding the same block (measured, a real
    JPEG): the same record, no difference."""
    rec = _iim((55, b"20190508"))
    block = _exif_block([(0x010F, 2, 4, b"Cam\x00"), (33723, 7, len(rec), rec)])
    j = _jpeg(hostile / "b [iptc2].jpg", exif=b"Exif\x00\x00" + block)
    _transcode(tmp_path, hostile, "--force-convert", "--distance", "1", "--from-jpeg")
    jx = hostile / "converted_jxl" / "b [iptc2].jxl"
    c = _c()
    sread = c._exiftool_readings(_load("jxl_recompressor")._G, [[j]])[0][str(j)]
    assert "IPTC:IPTC2:DateCreated" in sread, sorted(sread)[:20]
    assert not [x for x in _diff(j, jx, "jpeg->jxl") if x[0] == "IPTC"]


def _jpeg_with_icc(path, icc):
    from PIL import Image
    Image.new("RGB", (64, 48), (120, 80, 40)).save(path, "JPEG", quality=90, icc_profile=icc)
    return Path(path)


def _windows_icm():
    p = (Path(os.environ.get("SystemRoot", r"C:\Windows"))
         / "System32" / "spool" / "drivers" / "color" / "sRGB Color Space Profile.icm")
    if not p.is_file():
        pytest.skip("no sRGB Color Space Profile.icm")
    return p.read_bytes()


@needs_tools
def test_a_codestream_icc_blob_is_compared_byte_for_byte(tmp_path):
    """A JXL that holds its profile as an ICC blob in its codestream (a JPEG
    archive): djxl gives the blob back and it is compared with the source's
    bytes (24 real JPEGs were "unread" before); other bytes are "changed"."""
    c = _c()
    g = _load("jxl_recompressor")._G
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    icc = _windows_icm()
    j = _jpeg_with_icc(d / "c.jpg", icc)
    jx = d / "c.jxl"
    assert subprocess.run(["cjxl", str(j), str(jx)], capture_output=True).returncode == 0
    assert c._header_fields(jx)["icc"] is True
    seen = []
    c._codestream_icc_diff(j, jx, icc, "codestream", lambda *a: seen.append(a), g)
    assert not seen
    other = bytearray(icc)
    other[-1] ^= 1
    c._codestream_icc_diff(j, jx, bytes(other), "codestream", lambda *a: seen.append(a), g)
    assert seen and seen[0][2] == "changed"
    # both sides in a codestream: the blobs compared
    jx2 = d / "c2.jxl"
    assert subprocess.run(["cjxl", str(j), str(jx2)], capture_output=True).returncode == 0
    seen.clear()
    c._codestream_icc_diff(jx, jx2, "codestream", "codestream", lambda *a: seen.append(a), g)
    assert not seen


def _png_gama(path, gama, mode="RGB"):
    from PIL import Image
    buf = io.BytesIO()
    Image.new(mode, (32, 24), 100).save(buf, "PNG")
    b = buf.getvalue()
    chunk = b"gAMA" + struct.pack(">I", gama)
    ins = struct.pack(">I", 4) + chunk + struct.pack(">I", zlib.crc32(chunk) & 0xFFFFFFFF)
    Path(path).write_bytes(b[:33] + ins + b[33:])
    return Path(path)


@needs_tools
def test_a_png_s_gamma_is_the_jxl_s_gamma_encoding(tmp_path):
    """A PNG with gAMA and no other colour chunk is the sRGB primaries with
    that gamma: cjxl encodes it so and djxl's profile names it "g0.45455"
    (a real palette PNG: "no profile -> a colour encoding (gamma)")."""
    c = _c()
    d = tmp_path / HOSTILE
    d.mkdir(parents=True)
    p = _png_gama(d / "g.png", 45455)
    jx = d / "g.jxl"
    assert subprocess.run(["cjxl", str(p), str(jx), "-d", "1"],
                          capture_output=True).returncode == 0
    col = c._header_fields(jx)["colour"]
    assert col[3][0] == "gamma" and c._same_colour(c._png_gamma_colour(p), col)
    seen = []
    c._codestream_icc_diff(p, jx, None, "codestream", lambda *a: seen.append(a))
    assert not seen
    q = _png_gama(d / "h.png", 100000)
    c._codestream_icc_diff(q, jx, None, "codestream", lambda *a: seen.append(a))
    assert seen and seen[0][2] == "changed"
    prof = d / "g.icc"
    assert subprocess.run(["djxl", str(jx), str(d / "o.png"), f"--icc_out={prof}"],
                          capture_output=True).returncode == 0
    assert c._same_colour(c._libjxl_profile_colour(prof.read_bytes()), col)
    assert c._png_gamma_colour(_jpeg(d / "x.jpg")) is None


def test_the_toolkit_s_own_srgb_profile_is_the_srgb_encoding():
    """The transcoder's ImageMagick route assigns _generated_srgb_icc to a
    JXL whose colour is sRGB (10 real JPEGs turned back to their stored
    orientation): the same colour, whatever its date; another vendor's sRGB
    profile is still compared as bytes."""
    c = _c()
    from PIL import ImageCms
    assert c._libjxl_profile_colour(c._generated_srgb_icc()) == c._JXL_SRGB_COLOUR
    fresh = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    assert c._libjxl_profile_colour(fresh) == c._JXL_SRGB_COLOUR
    other = bytearray(fresh)
    other[-5] ^= 1
    assert c._libjxl_profile_colour(bytes(other)) is None


def _png_chunk_names(path):
    b, i, out = Path(path).read_bytes(), 8, []
    while i < len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        out.append((b[i + 4:i + 8].decode("latin-1"),
                    b[i + 8:i + 8 + min(n, 40)].split(b"\x00")[0].decode("latin-1")))
        i += 12 + n
    return out


@needs_tools
def test_a_png_export_holds_no_text_chunk_imagemagick_made(tmp_path, hostile):
    """jxl->png:derived (--to-srgb, ImageMagick's route): ImageMagick wrote
    every property it parsed as a tEXt (exif:*, xmp:*, 'Raw profile type
    icc') and an orNT chunk -- 148 chunks on 52 of 71 real exports. Gone:
    the EXIF and the XMP come from the metadata copy only."""
    from PIL import Image
    exif = Image.Exif()
    exif[0x010F] = "TestCam"
    exif[0x0110] = "Model J"
    exif[0x8769] = {0x829A: (1, 160), 0x9003: "2025:02:28 10:11:12"}
    _jpeg_with_icc(hostile / "d [x].jpg", _windows_icm())
    j = hostile / "d [x].jpg"
    im = Image.open(j)
    im.save(j, "JPEG", quality=90, exif=exif.tobytes(), icc_profile=im.info["icc_profile"])
    _transcode(tmp_path, hostile, "--force-convert", "--distance", "1", "--from-jpeg")
    jx = hostile / "converted_jxl" / "d [x].jxl"
    _transcode(tmp_path, jx.parent, "--format", "png", "--from-jxl", "--to-srgb")
    pngs = [p for p in jx.parent.rglob("*.png")]
    assert len(pngs) == 1, pngs
    names = _png_chunk_names(pngs[0])
    assert not [n for n in names if n[0] in ("tEXt", "zTXt", "orNT")], names
    assert ("eXIf", "II*") in [(n, k[:3]) for n, k in names] or any(n == "eXIf" for n, _k in names)
    assert not [x for x in _diff(jx, pngs[0], "jxl->png:derived") if x[0] == "PNG chunk"]


@needs_tools
def test_a_derivative_of_a_jpeg_archive_keeps_its_profile_s_bytes(tmp_path, hostile):
    """jxl->jxl:derived of a JPEG archive (its profile an ICC blob in the
    codestream): lossy cjxl turns the profile into an encoding, and the bytes
    ride as the jxlphoto-iccprofile token (22 of 67 real archives: "unread")."""
    icc = _windows_icm()
    j = _jpeg_with_icc(hostile / "e [arch].jpg", icc)
    _transcode(tmp_path, hostile, "--force-transcode", "--from-jpeg")
    jx = hostile / "converted_jxl" / "e [arch].jxl"
    c = _c()
    assert c._header_fields(jx)["icc"] is True
    j.unlink()
    rc, log = _run_planted(tmp_path, "jxl_recompressor.py", "none", "jxl->jxl:derived",
                           jx.parent, "--mode", "1", "--distance", "1", "--effort", "3",
                           "--resize-long", "32", "--jbrd-policy", "convert",
                           "--on-downgrade", "convert", "--on-regeneration", "convert",
                           "--on-unknown", "convert", "--on-scan", "convert")
    assert rc == 0, log[-3000:]
    outs = [p for p in jx.parent.rglob("*.jxl") if p != jx]
    assert len(outs) == 1, outs
    assert c._header_fields(outs[0])["icc"] is False
    rec = _load("jxl_recompressor")
    creator, tokens = rec._read_creator_and_relation(outs[0])
    assert rec._carried_icc(creator, tokens) == icc
    assert not [x for x in _diff(jx, outs[0], "jxl->jxl:derived") if x[0] == "ICC"]


def test_an_exif_the_reader_refuses_in_the_source_is_reported():
    """A camera's EXIF with Orientation twice in IFD0 (a real iPhone JPEG):
    the source and the output are "unread", reported; the output alone
    unread is the writer's fault -- unexpected."""
    c = _c()
    both = [(0, "EXIF", "source", "unread", "tag 274 twice"),
            (0, "EXIF", "output", "unread", "tag 274 twice")]
    for route in ("jpeg->jxl", "jxl->jpeg:derived", "jxl->jxl:derived", "tiff->jxl"):
        rep, bad = c._metadata_verdicts(_G(), route, both)
        assert len(rep) == 2 and not bad, route
        rep, bad = c._metadata_verdicts(_G(), route, both[1:])
        assert bad and not rep, route


def _orientation_twice_jpeg(path):
    block = _exif_block([(0x010F, 2, 4, b"Cam\x00"), (0x0112, 3, 1, b"\x01\x00"),
                         (0x0112, 3, 1, b"\x01\x00")])
    return _jpeg(path, exif=b"Exif\x00\x00" + block)


@needs_tools
def test_the_same_refused_exif_block_on_both_sides_is_the_same(tmp_path, hostile):
    """jpeg->jxl writes the JPEG's block as stored: when the raw reader
    refuses it on both sides and the output's block IS the source's, there
    is no difference."""
    j = _orientation_twice_jpeg(hostile / "f [o2].jpg")
    _transcode(tmp_path, hostile, "--force-convert", "--distance", "1", "--from-jpeg")
    jx = hostile / "converted_jxl" / "f [o2].jxl"
    assert jx.exists()
    assert not [x for x in _diff(j, jx, "jpeg->jxl") if x[0] == "EXIF"]
    other = _orientation_twice_jpeg(tmp_path / "other.jpg")
    other.write_bytes(other.read_bytes().replace(b"Cam\x00", b"Cax\x00", 1))
    got = [x for x in _diff(other, jx, "jpeg->jxl") if x[0] == "EXIF"]
    assert {x[1] for x in got} == {"source", "output"} and all(x[2] == "unread" for x in got)


def test_jpeg_segments_lost_are_reported_and_added_are_not():
    c = _c()
    lost = [(0, "JPEG segment", "COM comment (10 bytes)", "lost", "COM comment (10 bytes)")]
    rep, bad = c._metadata_verdicts(_G(), "jpeg->jxl", lost)
    assert rep and not bad
    rep, bad = c._metadata_verdicts(_G(), "jpeg->jxl", [lost[0][:3] + ("added", "x")])
    assert bad and not rep
    rep, bad = c._metadata_verdicts(_G(), "png->jxl", [(0, "PNG chunk", "tIME", "lost", "x")])
    assert rep and not bad


# ======================================== rules added on the suite's evidence
# Each rule below was added when a test of an earlier round met the enforced
# check; each test wants the rule to hold AND the same key to stay a
# difference when its condition does not.
class _GN(_G):
    def __init__(self, not_carried=(), exif_by_tag=(), keys=(), **k):
        super().__init__(**k)
        self._unarchived_content_sources = {os.path.normcase(str(p)): "x" for p in not_carried}
        self._unarchived_content_keys = {os.path.normcase(str(p)): set(keys)
                                         for p in not_carried}
        self._EXIF_BY_TAG = set(os.path.normcase(str(p)) for p in exif_by_tag)


def test_what_the_encoder_said_it_does_not_carry_is_reported_and_only_that(tmp_path):
    """if_not_carried: a TIFF in the encoder's _unarchived_content_sources
    (a `Not carried` line, the TIFF kept by its gate) -- its EXIF, maker note
    and private tags lost are reported; on another TIFF they are unexpected,
    and a value CHANGED stays unexpected on both."""
    c = _c()
    src, out = tmp_path / "s.tif", tmp_path / "o.jxl"
    lost = [(0, "ExifIFD", 42037, "lost", "x (type 16)"), (0, "tifftag", 37724, "lost", "x"),
            (0, "Photoshop", 34377, "lost", "5000 bytes"), (0, "MakerNotes", "37500", "bytes", "x")]
    named = [("ExifIFD", "42037"), ("tifftag", "37724"), ("Photoshop", "*"),
             ("MakerNotes", "*")]
    rep, bad = c._metadata_verdicts(_GN(not_carried=[src], keys=named), "tiff->jxl", lost,
                                    out, src)
    assert len(rep) == 4 and not bad
    rep, bad = c._metadata_verdicts(_GN(), "tiff->jxl", lost, out, src)
    assert not [r for r in rep if r[1] != "tifftag"] and len(bad) >= 3
    rep, bad = c._metadata_verdicts(_GN(not_carried=[src], keys=named), "tiff->jxl",
                                    [(0, "ExifIFD", 33434, "changed", "a -> b")], out, src)
    assert bad and not rep
    # N-5 of round 124's check: only what the encoder NAMED -- a TIFF held
    # for its maker note alone has its other losses unexpected.
    rep, bad = c._metadata_verdicts(_GN(not_carried=[src], keys=[("MakerNotes", "*")]),
                                    "tiff->jxl", lost, out, src)
    assert [r[1] for r in rep] == ["MakerNotes"], rep
    assert sorted(b[1] for b in bad) == ["ExifIFD", "Photoshop", "tifftag"], bad


def test_an_exif_copied_tag_by_tag_is_reported_and_only_then(tmp_path):
    """The transcoder's _ExifPlan fell back to the copy by tag (_EXIF_BY_TAG):
    what ExifTool rebuilds (531, 37121) is reported; the same loss after a
    block write is unexpected. An output EXIF cut past a JPEG's APP1 is
    reported on that route only."""
    c = _c()
    out = tmp_path / "o.jpg"
    lost = [(0, "IFD0", 531, "lost", "[1] (type 3)"), (0, "ExifIFD", 37121, "lost", "x")]
    for route in ("jpeg->jxl", "jxl->jpeg:derived"):
        rep, bad = c._metadata_verdicts(_GN(exif_by_tag=[out]), route, lost, out)
        assert len(rep) == 2 and not bad, route
        rep, bad = c._metadata_verdicts(_GN(), route, lost, out)
        assert len(bad) == 2, route
    cut = [(0, "EXIF", "output", "unread", "tag 37510 points outside the file")]
    rep, bad = c._metadata_verdicts(_GN(exif_by_tag=[out]), "jxl->jpeg:derived", cut, out)
    assert rep and not bad
    rep, bad = c._metadata_verdicts(_GN(), "jxl->jpeg:derived", cut, out)
    assert bad and not rep
    assert "if_exif_by_tag" not in str(c._REPORTED["tiff->jxl"])


def test_a_damaged_source_xmp_is_reported_only_when_copied_by_name(tmp_path):
    c = _c()
    out = tmp_path / "o.jxl"
    d = [(0, "XMP", "source", "unread", "the XMP packet is not XML (mismatched tag)")]
    rep, bad = c._metadata_verdicts(_G(by_name=[out]), "jpeg->jxl", d, out)
    assert rep and not bad
    rep, bad = c._metadata_verdicts(_G(), "jpeg->jxl", d, out)
    assert bad and not rep


def test_a_png_chunk_a_16_bit_export_cannot_hold_is_reported_an_added_one_is_not():
    c = _c()
    rep, bad = c._metadata_verdicts(_G(), "jxl->png", [(0, "PNG chunk", "bKGD", "lost", "x")])
    assert rep and not bad
    rep, bad = c._metadata_verdicts(_G(), "jxl->png", [(0, "PNG chunk", "bKGD", "added", "x")])
    assert bad and not rep


def test_pages_ignored_and_pages_missing_are_reported_a_count_changed_is_not():
    c = _c()
    rep, bad = c._metadata_verdicts(_G(), "tiff->jxl", [(0, "pages", "ignored", "lost", "x")])
    assert rep and not bad
    rep, bad = c._metadata_verdicts(_G(), "jxl->tiff", [(0, "pages", "missing", "lost", "x")])
    assert rep and not bad
    for route in ("tiff->jxl", "jxl->tiff"):
        rep, bad = c._metadata_verdicts(_G(), route, [(0, "pages", "count", "changed", "x")])
        assert bad and not rep, route


def test_the_declared_rules_name_their_condition():
    """The _MAY_CHANGE entries of round 124 with the condition _metadata_diff
    decides them by (their end-to-end cases: test_incomplete_groups, the
    a003/d2 reduced decodes, r119's M_1, the a026 dropped pages)."""
    c = _c()
    m = c._MAY_CHANGE
    assert m["jxl->tiff"][("pages", "missing")][1] == "if_incomplete_allowed"
    assert m["jxl->tiff"][("ICC", "profile")][1] == "if_reduced"
    assert m["tiff->jxl"][("pages", "preview")][1] == "if_lost"
    assert m["tiff->jxl"][("tifftag", "*")][1] == "if_lost_pointer"
    for code in c._PATCH_FOREIGN_LAYOUT_TAGS:
        assert m["jxl->tiff"][("IFD0", str(code))][1] == "if_lost"
    assert c._PATCH_FOREIGN_LAYOUT_TAGS is _load("jxl_tiff_decoder")._PATCH_FOREIGN_LAYOUT_TAGS


def test_an_existing_output_is_not_judged_on_the_marks_an_older_version_lacked(
        monkeypatch, tmp_path):
    """_metadata_judge (an output this run did not write): its provenance and
    the marks an older version did not write are not differences; the same
    tokens lost on an output the run writes are (and anything else lost on
    an existing output still is)."""
    c = _c()
    import logging
    g = _G()
    g.logger = logging.getLogger("r124test")
    diffs = [("tokens", "jxlphoto-codesum", "lost", "x"),
             ("tokens", "jxlphoto-src", "changed", "a -> b"),
             ("tokens", "jxlphoto-origin", "lost", "x")]
    monkeypatch.setattr(c, "_metadata_diff", lambda *a, **k: list(diffs))
    src, dst = tmp_path / "s.tif", tmp_path / "d.jxl"
    assert c._metadata_judge(g, src, dst, "tiff->jxl") is None
    with pytest.raises(c._MetadataMismatch):
        c._metadata_check(g, src, dst, "tiff->jxl")
    diffs.append(("ExifIFD", 33434, "lost", "1/250"))
    v = c._metadata_judge(g, src, dst, "tiff->jxl")
    assert v and v[0] == "unexpected"


@pytest.mark.parametrize("enc", ["utf-16-le", "utf-16-be", "utf-16", "utf-32", "utf-8"])
def test_an_xmp_packet_in_utf16_or_utf32_is_read(enc):
    """The readers stripped trailing NULs before parsing: a UTF-16LE packet
    lost its last character and an intact packet read as "not XML"
    (a044's control)."""
    c = _c()
    x = ('<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
         '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
         'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
         'xmlns:dc="http://purl.org/dc/elements/1.1/" dc:format="ok"/></rdf:RDF>'
         '</x:xmpmeta><?xpacket end="w"?>')
    vals, _p = c._xmp_text_map([x.encode(enc)])
    assert vals == {("http://purl.org/dc/elements/1.1/", "format"): "ok"}
    with pytest.raises(ValueError):
        c._xmp_text_map([x.encode(enc)[:-12]])


def _png_chunks_file(path, chunks):
    def chunk(t, d):
        return (struct.pack(">I", len(d)) + t + d
                + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    raw = chunk(b"IHDR", ihdr) + b"".join(chunk(t, d) for t, d in chunks)
    raw += chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00")) + chunk(b"IEND", b"")
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + raw)
    return path


def test_a_png_whose_colour_is_in_named_chunks_is_found(tmp_path):
    c = _c()
    p = _png_chunks_file(tmp_path / "a.png", [(b"sRGB", b"\x00"), (b"gAMA", b"\x00\x00\xb1\x8f")])
    assert c._png_named_colour_chunks(p) == {"sRGB"}
    q = _png_chunks_file(tmp_path / "b.png", [(b"iCCP", b"x\x00\x00"), (b"sRGB", b"\x00")])
    assert c._png_named_colour_chunks(q) == set()          # a profile: compared as bytes
    r = _png_chunks_file(tmp_path / "c.png", [(b"gAMA", b"\x00\x00\xb1\x8f")])
    assert c._png_named_colour_chunks(r) == set()          # a lone gAMA: _png_gamma_colour


def test_the_decoder_s_own_preview_page_is_counted_and_another_page_is_not(tmp_path):
    """_unrecorded_thumbnail_pages: a reduced page that is JPEG-compressed or
    not grey/RGB (the decoder's preview) is never archived nor recorded; a
    reduced RGB page or a full page is."""
    c = _c()
    p = build_tiff(tmp_path / "p.tif", [dict(bits=8), dict(bits=8, subfiletype=1,
                                                           ifd={262: S(6)})])
    tags, bo, n = c._tiff_page_tags(p, 0)
    assert c._unrecorded_thumbnail_pages(p, n, bo) == 1
    q = build_tiff(tmp_path / "q.tif", [dict(bits=8), dict(bits=8, subfiletype=1)])
    tags, bo, n = c._tiff_page_tags(q, 0)
    assert c._unrecorded_thumbnail_pages(q, n, bo) == 0


def test_an_origin_lost_is_reported_only_for_an_input_whose_marks_were_unread(tmp_path):
    c = _c()
    src = tmp_path / "s.tif"
    g = _GN()
    g._ORIGIN_UNREAD = {os.path.normcase(os.path.abspath(str(src)))}
    d = [(0, "tokens", "jxlphoto-origin", "lost", "x")]
    assert c._origin_unread_of(g, src)
    rep, bad = c._metadata_verdicts(g, "tiff->jxl", d, tmp_path / "o.jxl", src)
    assert rep and not bad
    g._ORIGIN_UNREAD = set()
    rep, bad = c._metadata_verdicts(g, "tiff->jxl", d, tmp_path / "o.jxl", src)
    assert bad and not rep


def test_a_maker_note_exiftool_reads_nothing_of_is_reported_a_changed_one_is_not():
    """B-1 of round 119's Sony JPEG: ExifTool reads nothing of the note and
    its copy drops the PrintIM -- reported, the JXL kept; a note ExifTool
    reads whose values changed stays unexpected."""
    c = _c()
    unparsed = [(0, "MakerNotes", "37500", "bytes", "54 -> 54 bytes; " + c._MN_NOTHING_READ
                 + " the source's maker note, and its bytes differ")]
    changed = [(0, "MakerNotes", "37500", "bytes", "54 -> 54 bytes; Quality: FINE -> NORMAL")]
    for route in ("jxl->tiff", "jpeg->jxl", "jxl->jxl"):
        rep, bad = c._metadata_verdicts(_G(), route, unparsed)
        assert rep and not bad, route
        rep, bad = c._metadata_verdicts(_G(), route, changed)
        assert bad and not rep, route



# ------------------------------------------- the battery's findings (round 124)
def test_layout_tags_of_a_source_exif_are_the_tiff_s_own_only_on_jxl_to_tiff():
    """A JPEG's EXIF IFD0 holding TIFF layout tags (a Pixel phone's
    ImageWidth/Length, a SilverFast TIFF saved as JPEG with its strip
    offsets): in a decoded TIFF those codes are the TIFF's own layout.
    Declared on jxl->tiff only, and never SampleFormat (round 119's rule)."""
    c = _c()
    for code in (254, 256, 257, 258, 262, 273, 277, 279):
        assert c._MAY_CHANGE["jxl->tiff"][("IFD0", str(code))][1] == "if_lost", code
        for route in ("jxl->jxl", "jpeg->jxl", "jxl->jpeg"):
            assert ("IFD0", str(code)) not in c._MAY_CHANGE[route], (route, code)
    assert ("IFD0", "339") not in c._MAY_CHANGE["jxl->tiff"]
    rule = c._MAY_CHANGE["jxl->tiff"][("IPTC", "IPTC:ApplicationRecordVersion")]
    assert rule[1] == "if_added"


def _srgb_icc():
    from PIL import ImageCms
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


@needs_tools
def test_a_jpeg_whose_exif_holds_a_tiff_s_ifd0_decodes_to_tiff(tmp_path, hostile):
    """The battery's bad_ifd1 JPEG (a SilverFast TIFF saved as JPEG): its
    EXIF IFD0 holds the TIFF's layout, its ICC (34675) and its IPTC (33723).
    Its archive decodes to a TIFF whose own ICC and IPTC tags hold them: no
    unexpected difference (15 at the first enforced battery); the TIFF tagged
    with the EXIF's profile instead of the codestream's encoding is said
    (reported). Another IPTC record in the TIFF is still a difference."""
    icc = _srgb_icc()
    rec = _iim((55, b"20190508"))
    block = _exif_block([(256, 4, 1, struct.pack("<I", 2067)),
                         (257, 4, 1, struct.pack("<I", 3000)),
                         (258, 3, 3, struct.pack("<3H", 16, 16, 16)),
                         (262, 3, 1, struct.pack("<H", 2)),
                         (271, 2, 4, b"HDR\x00"),
                         (277, 3, 1, struct.pack("<H", 3)),
                         (33723, 4, len(rec) // 4 + 1, rec.ljust(len(rec) // 4 * 4 + 4, b"\x00")),
                         (34675, 7, len(icc), icc)])
    j = _jpeg(hostile / "c [layout] 1.jpg", exif=b"Exif\x00\x00" + block)
    _transcode(tmp_path, hostile, "--force-transcode", "--from-jpeg")
    jx = hostile / "converted_jxl" / (j.stem + ".jxl")
    assert jx.is_file()
    out = tmp_path / "tif [t] 2"
    rc, log = _run_planted(tmp_path, "jxl_tiff_decoder.py", "none", "jxl->tiff", jx.parent,
                           out, "--mode", "0", "--workers", "1", "--no-preview")
    assert rc == 0, log[-3000:]
    assert "unexpected difference(s) from the source" not in log, log[-3000:]
    tif = out / (j.stem + ".tif")
    diffs = _diff(jx, tif, "jxl->tiff")
    assert [(g_, k, kind) for g_, k, kind, _d in diffs] == [("ICC", "profile", "changed")], diffs
    c = _c()
    rep, bad = c._metadata_verdicts(_G(), "jxl->tiff", [(0,) + tuple(d) for d in diffs])
    assert rep and not bad
    # the same TIFF against another record: the IPTC field is a difference
    other = _exif_block([(271, 2, 4, b"HDR\x00"),
                         (33723, 7, len(_iim((55, b"20200101"))), _iim((55, b"20200101")))])
    j2 = _jpeg(tmp_path / "o.jpg", exif=b"Exif\x00\x00" + other)
    k2 = tmp_path / "o.jxl"
    subprocess.run(["cjxl", str(j2), str(k2), "--lossless_jpeg=1", "-e", "1"],
                   capture_output=True, check=True)
    assert [d for d in _diff(k2, tif, "jxl->tiff") if d[0] == "IPTC"]


def _png_with_chunk(path, chunk_type, data):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (32, 24), (90, 120, 30)).save(buf, "PNG")
    raw = buf.getvalue()
    at = raw.index(b"IDAT") - 4
    body = chunk_type + data
    chunk = struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    Path(path).write_bytes(raw[:at] + chunk + raw[at:])
    return Path(path)


def _imagemagick_iptc(iim):
    h = iim.hex()
    lines = "\n".join(h[i:i + 72] for i in range(0, len(h), 72))
    text = f"\nIPTC profile\n{len(iim):8d}\n{lines}\n".encode("ascii")
    return b"Raw profile type iptc\x00\x00" + zlib.compress(text)


@needs_tools
def test_a_png_s_iptc_record_in_a_raw_profile_chunk_rides_as_its_token(tmp_path, hostile):
    """The battery's ImageMagick PNG: its IPTC record lives in a zTXt "Raw
    profile type iptc" chunk, which round 123 carries whole as a
    jxlphoto-pngchunk token -- every field is carried (4 fields with no XMP
    twin were unexpected at the first enforced battery). A JXL without the
    token still loses them."""
    rec = _iim((10, b"3"), (62, b"20260429"), (63, b"130401+0900"))
    p = _png_with_chunk(hostile / "b [iptc] 1.png", b"zTXt", _imagemagick_iptc(rec))
    c = _c()
    sread = c._exiftool_readings(_load("jxl_recompressor")._G, [[p]])[0][str(p)]
    assert "IPTC:DigitalCreationDate" in sread, sorted(sread)[:30]
    assert c._png_iptc_chunks(p) and c._png_iptc_chunks(p)[0][0] == "zTXt"
    rc, log = _run_planted(tmp_path, "jxl_jpeg_transcoder.py", "none", "png->jxl", hostile,
                           "--mode", "1", "--force-convert", "--distance", "1")
    assert rc == 0, log[-3000:]
    jx = hostile / "converted_jxl" / (p.stem + ".jxl")
    assert not [d for d in _diff(p, jx, "png->jxl") if d[0] == "IPTC"]
    bare = tmp_path / "bare.jxl"
    subprocess.run(["cjxl", str(p), str(bare), "-d", "1", "-e", "1"],
                   capture_output=True, check=True)
    got = {d[1] for d in _diff(p, bare, "png->jxl") if d[0] == "IPTC"}
    assert "IPTC:DigitalCreationDate" in got, got
