"""R9 of the 2026-11-30 audit fixes (no new version): messages, the `setup` and
the manifest loader. Nothing here changes what a conversion does; each test
pins the words (or the setup/manifest behaviour) the round corrected, in a
folder with Japanese, [ ], a space and `100%off %d`. Each one fails on
v2.31.1-dev13 except the controls named in the report.
"""
import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import jxl_jpeg_transcoder as tr
import jxl_photo as wp
import jxl_photo_common as common
import jxl_recompressor as rec
import jxl_tiff_decoder as dec
import jxl_tiff_encoder as enc

REPO = Path(__file__).resolve().parent.parent
HOSTILE = "250118_吾妻山公園 [FINAL] 100%off %d"


def _flat(text):
    return " ".join(str(text).split())


# ------------------------------------------------------------ A-114: --help
def test_the_encoders_help_says_what_the_code_does():
    text = _flat(enc.build_parser().format_help())
    assert "jxl-thumb is the registered .jxl handler" in text
    assert text.count("neither a Software tag nor camera EXIF") == 2     # scans + scan-distance
    assert "auto = lossless outputs only (default)" not in text


# --------------------------------------------- A-117: the transcoder's words
def test_a_16bit_jpeg_request_refusal_says_to_name_png(tmp_path):
    d = tmp_path / HOSTILE
    d.mkdir()
    (d / "DSC_0001 (2).jxl").write_bytes(b"x")
    r = subprocess.run([sys.executable, str(REPO / "jxl_jpeg_transcoder.py"), str(d),
                        "--force-convert", "--decode", "--format", "jpeg",
                        "--bit-depth", "16", "--delete-source", "--delete-confirm-off"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=120, stdin=subprocess.DEVNULL)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "say --format png" in _flat(r.stderr), r.stderr


def test_the_gate_texts_name_the_cause():
    src = (REPO / "jxl_jpeg_transcoder.py").read_text(encoding="utf-8")
    flat = _flat(src)
    assert "NO provenance check" not in flat
    assert "this JXL is damaged or is the archive of another JPEG" in flat.replace('" f"', "")


# -------------------------------------------- A-118: the decoder's UNCHECKED
@pytest.mark.parametrize("stderr", ["Warning: [minor] Bad offset for MakerNoteUnknown tag",
                                    "Warning: Unrecognized maker notes",
                                    "Warning: [Minor] MAKER NOTES offset"])
def test_unchecked_maker_notes_are_said_whatever_the_spelling(stderr, monkeypatch, caplog):
    monkeypatch.setattr(dec, "EXIFTOOL_IGNORE_MINOR", True)
    dec._minor_metadata_unchecked.clear()
    tiff = Path(HOSTILE) / "htc (2).tif"
    r = SimpleNamespace(returncode=0, stderr=stderr, stdout="")
    with caplog.at_level(logging.WARNING, logger=dec.logger.name):
        dec._note_minor_metadata(r, tiff, ())
    assert "METADATA WRITTEN UNCHECKED" in caplog.text, caplog.text
    dec._minor_metadata_unchecked.clear()


def test_a_write_with_no_maker_notes_says_nothing(monkeypatch, caplog):
    monkeypatch.setattr(dec, "EXIFTOOL_IGNORE_MINOR", True)
    dec._minor_metadata_unchecked.clear()
    r = SimpleNamespace(returncode=0, stderr="Warning: Tag 'X' is not writable", stdout="")
    with caplog.at_level(logging.WARNING, logger=dec.logger.name):
        dec._note_minor_metadata(r, Path(HOSTILE) / "a.tif", ())
    assert "UNCHECKED" not in caplog.text


# ------------------------------------------------ A-147: the decoder's refusal
def test_an_unreadable_tiff_is_not_called_the_original_master(tmp_path, monkeypatch):
    t = tmp_path / HOSTILE / "a (2).tif"
    t.parent.mkdir()
    t.write_bytes(b"II*\x00")
    monkeypatch.setattr(dec, "_read_source_markers_batch",
                        lambda paths, **k: {str(p): {"src": None, "srcsum": None,
                                                     "unread": True} for p in paths})
    why = dec._not_ours_why(t)
    assert "could not be read" in why and "--overwrite" not in why and "original" not in why, why


def test_control_a_tiff_without_a_marker_is_still_the_original_master(tmp_path, monkeypatch):
    t = tmp_path / HOSTILE / "a (2).tif"
    t.parent.mkdir()
    t.write_bytes(b"II*\x00")
    monkeypatch.setattr(dec, "_read_source_markers_batch",
                        lambda paths, **k: {str(p): {"src": None, "srcsum": None}
                                            for p in paths})
    assert "original master" in dec._not_ours_why(t)


# ------------------------------------------------ A-148: the guard's hint
@pytest.mark.parametrize("script", [enc, dec, rec, tr])
def test_the_renamed_folder_hint_only_for_a_refusal_that_names_another(script):
    other = script._guard_refusal_hint(False, ["it was made from a different source (its "
                                               "provenance marker names another file)"])
    assert any("Renamed/moved folder" in l for l in other)
    for reason in ("its provenance markers could not be read (the exiftool batch failed)",
                   "it is a lossless JPEG archive (jbrd)"):
        lines = script._guard_refusal_hint(False, [reason])
        assert not any("Renamed/moved folder" in l or "--no-overwrite-guard" in l
                       for l in lines), lines
        assert any("Details:" in l for l in lines)
    # control: no reasons given = the old, whole hint
    assert any("Renamed/moved folder" in l for l in script._guard_refusal_hint(False))


# ------------------------------------------------ A-163 / F3-3-06: recompressor
def _truncated_jxl(folder):
    from PIL import Image
    folder.mkdir(parents=True, exist_ok=True)
    png = folder / "src.png"
    import numpy as np
    arr = (np.add.outer(np.arange(64), np.arange(64)) % 256).astype("uint8")
    Image.fromarray(np.stack([arr, arr[::-1], arr.T], axis=-1)).save(png)
    jxl = folder / "DSC_0001 (2).jxl"
    subprocess.run(["cjxl", str(png), str(jxl), "-d", "1", "-e", "3"], check=True,
                   capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    png.unlink()
    data = jxl.read_bytes()
    jxl.write_bytes(data[: len(data) // 2])
    return jxl


@pytest.mark.skipif(not shutil.which("cjxl"), reason="needs cjxl")
def test_a_truncated_jxl_is_not_blamed_on_memory(tmp_path):
    folder = tmp_path / HOSTILE
    _truncated_jxl(folder)
    env = dict(os.environ, JXLPHOTO_LOG_DIR=str(tmp_path / "logs"), JXLPHOTO_SETTINGS="",
               APPDATA=str(tmp_path / "appdata"), JXLPHOTO_JXL_THUMB="0",
               PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, str(REPO / "jxl_recompressor.py"), str(folder),
                        "--mode", "1", "--workers", "1", "--overwrite"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=300, stdin=subprocess.DEVNULL, env=env)
    out = r.stdout + r.stderr
    assert r.returncode != 0, out
    assert "ran out of" not in out, out[-3000:]


def test_the_memory_hint_still_counts_a_real_memory_error():
    detail = "cjxl: std::bad_alloc"
    assert any(s in detail.lower() for s in rec._MEMORY_ERROR_SIGNATURES)
    assert not any(w in detail.lower() for w in rec._NOT_MEMORY_WORDS)
    truncated = "Input file is truncated | Getting pixel data failed."
    assert any(s in truncated.lower() for s in rec._MEMORY_ERROR_SIGNATURES)
    assert any(w in truncated.lower() for w in rec._NOT_MEMORY_WORDS)


# ------------------------------------------------ R8b: the Ctrl+C line
def test_the_interrupted_line_does_not_say_planning_for_the_end_of_a_run():
    assert "planning" in common._interrupted_exit.__defaults__[0]
    assert common._interrupted_exit.__defaults__[0].startswith("outside the conversion")


# ------------------------------------------------ R8b: a long temp folder
def _logger_g(temp_dir):
    lines = []
    g = SimpleNamespace(TEMP_DIR=temp_dir,
                        logger=SimpleNamespace(warning=lines.append))
    return g, lines


@pytest.mark.skipif(os.name != "nt", reason="the temp-path limit is Windows'")
def test_a_temp_folder_of_233_to_260_characters_with_magick_is_warned(tmp_path, monkeypatch):
    monkeypatch.setattr(common.shutil, "which", lambda name: "magick.exe")
    long = "C:\\" + "t" * 235
    g, lines = _logger_g(long)
    common._warn_if_temp_path_long(g)
    assert len(lines) == 1 and "260-character" in lines[0]
    # controls: a short folder, 261 or more (the refusal's), and no ImageMagick
    for folder in ("C:\\tmp 写真 [x]", "C:\\" + "t" * 262):
        g, lines = _logger_g(folder)
        common._warn_if_temp_path_long(g)
        assert lines == []
    monkeypatch.setattr(common.shutil, "which", lambda name: None)
    g, lines = _logger_g(long)
    common._warn_if_temp_path_long(g)
    assert lines == []


# ------------------------------------------------ the wizard's texts (A-125)
def test_mode_8_names_the_directions_output_format():
    assert "TIFF next to each source" in wp._mode_0_8_text("jxl", "tiff")[1]
    assert "JXL next to each source" in wp._mode_0_8_text("tiff", "jxl")[1]


# ------------------------------------------------ the manifest loader (A-122)
@pytest.fixture
def menu(tmp_path, monkeypatch):
    """A menu on a throwaway config (never the user's real one)."""
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path",
                        lambda self: tmp_path / ".jxl_tools_config.json")
    cfg = wp.ConfigManager()
    return wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg))


def _wizard(monkeypatch, menu):
    errors = []
    monkeypatch.setattr(menu, "_print_error", errors.append)
    return menu, errors


def _load(w, path, origin="jxl", dest="jpeg"):
    return w._load_manifest_entries(str(path), origin, dest, [])


def _csv(tmp_path, text, encoding="utf-8-sig", name="m.csv"):
    folder = tmp_path / HOSTILE
    folder.mkdir(exist_ok=True)
    p = folder / name
    p.write_bytes(text.encode(encoding))
    return p


def test_a_direction_in_capitals_matches(tmp_path, monkeypatch, menu):
    w, errors = _wizard(monkeypatch, menu)
    p = _csv(tmp_path, "Source,Destination,Mode,Direction\r\nC:\\a,C:\\b,1,JXL2JPEG\r\n")
    assert _load(w, p) is not None and not errors, errors


def test_utf16_gets_its_own_message(tmp_path, monkeypatch, menu):
    w, errors = _wizard(monkeypatch, menu)
    p = _csv(tmp_path, "Source,Destination,Mode,Direction\r\nC:\\a,C:\\b,1,jxl2jpeg\r\n",
             encoding="utf-16")
    assert _load(w, p) is None
    assert "UTF-16" in errors[0] and "ANSI" not in errors[0], errors


def test_control_ansi_keeps_its_message(tmp_path, monkeypatch, menu):
    w, errors = _wizard(monkeypatch, menu)
    p = _csv(tmp_path, "Source,Destination,Mode,Direction\r\nC:\\写真,C:\\b,1,jxl2jpeg\r\n",
             encoding="cp932")
    assert _load(w, p) is None
    assert "ANSI" in errors[0], errors


@pytest.mark.parametrize("first", ["sep=,", "sep=;"])
def test_the_sep_line_of_excel_is_not_an_entry(tmp_path, monkeypatch, menu, first):
    w, errors = _wizard(monkeypatch, menu)
    p = _csv(tmp_path, f"{first}\r\nSource,Destination,Mode,Direction\r\n"
                       f"C:\\a,C:\\b,1,jxl2jpeg\r\n")
    got = _load(w, p)
    assert got is not None and len(got) == 1 and not errors, (got, errors)


def test_a_tab_separated_header_is_refused_by_name(tmp_path, monkeypatch, menu):
    w, errors = _wizard(monkeypatch, menu)
    p = _csv(tmp_path, "Source\tDestination\tMode\tDirection\r\nC:\\a\tC:\\b\t1\tjxl2jpeg\r\n")
    assert _load(w, p) is None
    assert "a tab" in errors[0], errors


# ------------------------------------------------ the recompressor's summary
def test_the_dry_run_of_menu_6_does_not_promise_written(tmp_path, monkeypatch):
    text = (REPO / "jxl_recompressor.py").read_text(encoding="utf-8")
    assert "would be tried" in text and "WOULD TRY" in text
