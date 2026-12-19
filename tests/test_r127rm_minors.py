"""Round 127R-m (2.31.2-dev5): the minors of the round 127R check.

- m1: the WARNING for a recorded copy whose photo is there said "is the photo
  the run converts" also when this run does not take the photo (its folder
  excluded, mode 0 over the JXL folder, the copy given alone).
- m2: a one-file run, or a serve job, on a recorded file answered "exit 0,
  nothing written, nothing said" (serve: `not_perfect: []`): photo-backup
  took it for a failed conversion (JP-3). It now says the file was left out
  on purpose: a WARNING, and an entry in the run's list / --summary-json /
  the serve answer's `not_perfect` (class safety_gate, action "left out of
  the run", file = the input).
- m6: the INFO line said "the size and date of the record" (the record holds
  no date: the photo's date is compared).

Hostile folder and file names, REAL cjxl/djxl/exiftool for the end-to-end
cells (skipped without them). The cells that change fail on de59925
(JXLPHOTO_SCRIPTS_UNDER_TEST=<a git archive of it>).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_r127r_recorded_copy as r127r  # noqa: E402

SCRIPTS = r127r.SCRIPTS
NAME, HOSTILE = r127r.NAME, r127r.HOSTILE
needs_tools, needs_gain = r127r.needs_tools, r127r.needs_gain
SINGLE = "it is the one file this run was given: no output is written for it"
ACTION = "left out of the run"
CONVERTS = "is the photo the run converts"


def _left_line(text, copy):
    lines = [ln for ln in text.splitlines() if "Left out: " + str(copy) + " -- " in ln]
    assert lines, text[-3000:]
    return lines[0]


# ------------------------------------------------------------------ m1
@pytest.mark.parametrize("taken", [True, False])
def test_m1_the_photo_the_run_converts_only_when_it_is_a_source(tmp_path, monkeypatch, taken):
    enc = r127r._load("jxl_tiff_encoder")
    com, g = enc._common, enc._G
    said = []
    monkeypatch.setattr(enc.logger, "warning", lambda m, *a, **k: said.append(m))
    enc._reset_not_perfect()
    com._note_recorded_original(g, tmp_path / "c [1].tif", tmp_path / "p [1].tif", "other",
                                tmp_path / "p [1].jxl", taken=taken)
    assert len(said) == 1, said
    assert (CONVERTS in said[0]) == taken, said
    assert "p [1].tif is still there" in said[0], said
    enc._reset_not_perfect()


_M1_JOBS = {"m6-excluded": False, "m0-jxl-folder": False, "the copy alone": False,
            "m8": True, "m6": True}


@needs_tools
@pytest.mark.parametrize("job", list(_M1_JOBS))
def test_m1_end_to_end_an_edited_copy_in_every_job(tmp_path, job):
    """State 2 (the copy edited, its photo there): the WARNING says the photo
    "is the photo the run converts" only in the jobs that take the photo
    (mode 6 and mode 8 over the tree); with TIFF16 excluded, over the JXL
    folder alone and the copy alone, "is still there". de59925 said it in
    all five."""
    base, root, src, jf = r127r._make(tmp_path, "edited")
    copy = jf / NAME
    args = {"m6-excluded": [root, "--mode", "6", "--exclude-folders", "TIFF16"],
            "m0-jxl-folder": [jf, "--mode", "0"],
            "the copy alone": [copy, "--mode", "0"],
            "m8": [root, "--mode", "8"],
            "m6": [root, "--mode", "6"]}[job]
    h = r127r._md5(copy)
    rc, text = r127r._run(tmp_path, "jxl_tiff_encoder.py", *args)
    assert rc == 0 and "REFUSING" not in text, text[-3000:]
    line = _left_line(text, copy)
    assert "| WARNING |" in line, line
    assert (CONVERTS in line) == _M1_JOBS[job], line
    assert f"{NAME} is still there" in line, line
    assert r127r._md5(copy) == h


# ------------------------------------------------------------------ m6 (the words)
def test_m6_the_info_line_names_what_is_compared(tmp_path, monkeypatch):
    enc = r127r._load("jxl_tiff_encoder")
    com, g = enc._common, enc._G
    said = []
    monkeypatch.setattr(enc.logger, "info", lambda m, *a, **k: said.append(m))
    enc._reset_not_perfect()
    com._note_recorded_original(g, tmp_path / "c [1].tif", tmp_path / "p [1].tif", "copy",
                                tmp_path / "p [1].jxl")
    assert len(said) == 1 and "date of the record" not in said[0], said
    assert "the size recorded, and the date of p [1].tif" in said[0], said
    assert not g._NOT_PERFECT, "an untouched copy in a run of many files is not listed"
    enc._reset_not_perfect()


# ------------------------------------------------------------------ m2
def _serve(tmp, script, inp, out, options):
    job = json.dumps({"id": "1", "input": str(inp), "output": str(out)}) + "\n"
    r = subprocess.run([sys.executable, str(SCRIPTS / script), "--serve", *options],
                       input=job, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=r127r._env(tmp), timeout=900)
    answers = [json.loads(ln) for ln in r.stdout.splitlines() if ln.startswith('{"id"')]
    assert r.returncode == 0 and len(answers) == 1, r.stdout[-2000:] + r.stderr[-2000:]
    return answers[0], r.stdout + r.stderr


def _summary(text):
    for ln in text.splitlines():
        if ln.startswith("##JXLSUM## "):
            return json.loads(ln[len("##JXLSUM## "):])
    raise AssertionError(text[-3000:])


def _check_entry(entries, inp):
    mine = [e for e in entries if os.path.normcase(e["file"]) == os.path.normcase(str(inp))]
    assert len(mine) == 1, entries
    assert mine[0]["class"] == "safety_gate" and mine[0]["action"] == ACTION, mine
    assert SINGLE in mine[0]["reason"], mine
    return mine[0]


def _no_output(out):
    return sorted(p.name for p in Path(out).iterdir() if p.suffix.lower() == ".jxl") == []


# The encoder's library copies, as a `complete` run left them (photo-backup's
# `encode <file> <work> --mode 0` sends any TIFF of the library): the layered
# TIFF untouched, the same copy edited, a CMYK TIFF (no JXL at all).
_ENC_STATES = {"untouched": ("untouched", NAME), "edited": ("edited", NAME),
               "cmyk": ("F_untouched", "c.tif")}
_ENC_HOW = ("call", "call-complete", "serve")


@needs_tools
@pytest.mark.parametrize("how", _ENC_HOW)
@pytest.mark.parametrize("state", list(_ENC_STATES))
def test_m2_the_encoder_says_its_one_file_was_left_out(tmp_path, state, how):
    """de59925: exit 0, nothing written, `not_perfect: []` in the serve
    answer (the untouched copy and the CMYK copy: an INFO line at most). Now
    exit 0 and nothing written as before (R1 is not changed), and the input
    is named as left out on purpose where a caller reads it."""
    kind, name = _ENC_STATES[state]
    base, root, src, jf = r127r._make(tmp_path, kind)
    copy = jf / name
    out = tmp_path / "work"
    out.mkdir()
    h = r127r._md5(copy)
    opts = ["--mode", "0", "--workers", "1"]
    if how == "serve":
        ans, text = _serve(tmp_path, "jxl_tiff_encoder.py", copy, out, opts)
        assert ans["exit"] == 0 and ans["outputs"] == [] and ans["error"] == "", ans
        entry = _check_entry(ans["not_perfect"], copy)
        assert entry["output"] == ("" if state != "edited" else entry["output"]), entry
    else:
        extra = ["--on-imperfect", "complete"] if how == "call-complete" else []
        rc, text = r127r._run(tmp_path, "jxl_photo.py", "encode", copy, out, *opts, *extra,
                              "--summary-json")
        assert rc == 0, text[-3000:]
        line = _left_line(text, copy)
        assert "| WARNING |" in line and SINGLE in line, line
        _check_entry(_summary(text)["not_perfect"], copy)
    assert _no_output(out), sorted(p.name for p in out.iterdir())
    assert r127r._md5(copy) == h
    assert "ORIGINAL COPIED" not in text


@needs_tools
def test_m2_a_one_file_run_on_a_photo_says_nothing_new(tmp_path):
    """The photo itself, given alone (or a file no record names): converted
    as before, no "left out" entry."""
    base, root, src, jf = r127r._make(tmp_path, "untouched")
    out = tmp_path / "work"
    out.mkdir()
    ans, text = _serve(tmp_path, "jxl_tiff_encoder.py", src / r127r.PERFECT, out,
                       ["--mode", "0", "--workers", "1"])
    assert ans["exit"] == 0 and ans["outputs"] == ["p [1].jxl"], ans
    assert not [e for e in ans["not_perfect"] if e["action"] == ACTION], ans


@needs_tools
@pytest.mark.parametrize("how", ["call", "serve"])
@pytest.mark.parametrize("kind", ["png", "gainmap"])
def test_m2_the_transcoder_says_its_one_file_was_left_out(tmp_path, kind, how):
    """The transcoder's copies (a PNG with a private chunk sent by `all`; a
    gain-map JPEG sent by a lossy `complete`, photo-backup's `transcode
    <file> <work> --mode 0 --force-transcode`): de59925 answered exit 0,
    nothing, `not_perfect: []`."""
    if kind == "gainmap" and not r127r.GAIN.is_file():
        pytest.skip("needs the owner's fixtures (JXLPHOTO_FIXTURES)")
    base, root, src, jf, name, route = r127r._trn_tree(tmp_path, kind)
    copy = jf / name
    out = tmp_path / "work"
    out.mkdir()
    h = r127r._md5(copy)
    opts = ["--mode", "0", "--workers", "1"] + (["--force-transcode"] if kind == "gainmap"
                                                 else [])
    if how == "serve":
        ans, text = _serve(tmp_path, "jxl_jpeg_transcoder.py", copy, out, opts)
        assert ans["exit"] == 0 and ans["outputs"] == [] and ans["error"] == "", ans
        _check_entry(ans["not_perfect"], copy)
    else:
        rc, text = r127r._run(tmp_path, "jxl_photo.py", "transcode", copy, out, *opts,
                              "--summary-json")
        assert rc == 0, text[-3000:]
        line = _left_line(text, copy)
        assert "| WARNING |" in line and SINGLE in line, line
        _check_entry(_summary(text)["not_perfect"], copy)
    assert _no_output(out), sorted(p.name for p in out.iterdir())
    assert r127r._md5(copy) == h


@needs_tools
def test_m2_an_untouched_copy_given_alone_writes_no_list_line(tmp_path):
    """The entry names no output: a one-file run whose output folder is the
    JXL folder itself leaves that folder's list as it was (a line there
    would stay for a file no later run lists)."""
    base, root, src, jf = r127r._make(tmp_path, "untouched")
    copy = jf / NAME
    listed = jf / "jxlphoto_not_perfect.txt"
    before = listed.read_bytes() if listed.exists() else None
    rc, text = r127r._run(tmp_path, "jxl_tiff_encoder.py", copy, jf, "--mode", "0")
    assert rc == 0 and SINGLE in _left_line(text, copy), text[-3000:]
    assert (listed.read_bytes() if listed.exists() else None) == before
