"""Round 127R (2.31.2-dev4): "a recorded copy is never a photo".

The re-plan of 2026-12-19 (AI_tools 261219_round127_replan, section 5.1),
approved by the owner: `_recorded_original_verdict` is two rules decided from
`stat` alone, for the encoder, the transcoder and the wizard's plan alike:
- R1: a file its folder's `jxlphoto_sent_originals.txt` names, with its
  photo there, is left out of every run, in every job and layout, whatever
  its bytes;
- R2: with its photo gone, it is left out while a file is at the output this
  run plans for it; with nothing there it IS the photo (converted).
Only a doubt of identity stays v2.31.2-dev2's. The words say the facts and
one advice: "give it another name".

This file is the table of the re-plan (sections 3.2 and 3.3) as a test: 13
states x 17 jobs of the encoder (the seed is the planner's rp_rows.py), the
rows of an independent review (the photo there but not a source of the run;
state 6 at its second run), the owner's chain (manifest presets), a smaller
table of the transcoder, plan = run, and the words. Hostile folder and file
names, REAL cjxl/djxl/exiftool (skipped without them). The cells the round
changes fail on 347b37a (JXLPHOTO_SCRIPTS_UNDER_TEST=<a git archive of it>).
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile
from _kept_bytecode import RUN
from _r128_helpers import shot

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
HOSTILE = "190815_Film_伊豆沼_夏 [FINAL] 50%"
NAME = "a [1] 50%off.tif"
PERFECT = "p [1].tif"
LEDGER = "jxlphoto_sent_originals.txt"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
FIXTURES = Path(os.environ.get("JXLPHOTO_FIXTURES") or r"E:\TESTE")
GAIN = FIXTURES / "JPEG_varied" / "mpo_pixel7a_gainmap_urniso__PXL_20250111_150408169~2.jpg"
needs_gain = pytest.mark.skipif(not GAIN.is_file(),
                                reason="needs the owner's fixtures (JXLPHOTO_FIXTURES)")
DEL = ["--delete-source", "--delete-confirm-off"]
CMP = ["--on-imperfect", "complete"]
# The advice texts no run may give for a recorded file (m1-m3 of fix-check 6,
# the re-plan's section 4).
FORBIDDEN = ("keep the one you want", "move it out", "move this file out",
             "out of the JXL folder", "remove the old JXL", "check it before you delete",
             "delete it", "never put it back", "keep that JXL")
_MODS = {}


def _load(name):
    if name not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(f"r127r_{name}",
                                                          str(SCRIPTS / f"{name}.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.path.remove(str(SCRIPTS))
        _MODS[name] = mod
    return _MODS[name]


def _env(tmp, **extra):
    (tmp / "appdata").mkdir(parents=True, exist_ok=True)
    return {**os.environ, "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "JXLPHOTO_SETTINGS": "",
            "JXLPHOTO_JXL_THUMB": "0", "JXLPHOTO_NO_UPDATE_CHECK": "1",
            "APPDATA": str(tmp / "appdata"), "PYTHONIOENCODING": "utf-8", "COLUMNS": "400",
            **extra}


def _run(tmp, script, *args, timeout=900, cwd=None, env=None):
    r = subprocess.run([sys.executable, str(SCRIPTS / script)] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=env or _env(tmp), stdin=subprocess.DEVNULL,
                       cwd=cwd)
    return r.returncode, r.stdout + r.stderr


def _md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def _tiff(path, seed=1, layered=False, pages=1):
    """A small photo-like 16-bit TIFF; every seed gives the same size (one
    layered TIFF is the size of another layered one). Orientation 1 is
    written, as a camera export does."""
    rng = np.random.default_rng(seed)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:48, 0:64]
    extra = [(37724, 7, 16, b"\x00" * 16, True)] if layered else []    # class B
    extra.append((274, 3, 1, 1, True))
    with tifffile.TiffWriter(path) as w:
        for i in range(pages):
            base = np.stack([x * 900 + 2000, y * 1200 + 3000, (x + y) * 500 + 1000], -1)
            img = np.clip(base + rng.normal(0, 300, base.shape) + i * 400, 0,
                          65535).astype(np.uint16)
            w.write(img, photometric="rgb", extratags=extra, metadata=None)
    return shot(path)


def _cmyk(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:32, 0:48]
    img = (np.stack([x * 3, y * 4, x + y, x * 0 + 10], -1) % 256).astype(np.uint8)
    tifffile.imwrite(path, img, photometric="separated", metadata=None)
    return path


def _shift(path, secs):
    st = os.stat(path)
    os.utime(path, (st.st_atime + secs, st.st_mtime + secs))


def _edit_pixel(path):
    """The same size: one sample of the picture changed (a retouch)."""
    with tifffile.TiffFile(path) as t:
        off = t.pages[0].dataoffsets[0] + 1000
    b = bytearray(Path(path).read_bytes())
    b[off] ^= 0x5A
    Path(path).write_bytes(bytes(b))


# ---------------------------------------------------------------- the states
# A mode-6 `complete` run copied the original of a layered TIFF (class B; for
# the F_ states also a CMYK TIFF, class F, no JXL) into 16B_JXL; then one
# state is made by hand. The numbers are the re-plan's (section 3.2).

def _st_none(src, jf):              # 0. no recorded copy: the first run was plain
    pass


def _st_untouched(src, jf):         # 1. the copy untouched, photo there
    pass


def _st_edited(src, jf):            # 2. the copy edited where it is, photo there
    _edit_pixel(jf / NAME)
    _shift(jf / NAME, 60)


def _st_resaved(src, jf):           # 3. the photo saved again (still layered)
    _tiff(src / NAME, 7, True)
    _shift(src / NAME, 3600)


def _st_resaved_flat(src, jf):      # 3b. the photo saved again, perfect now
    _tiff(src / NAME, 8, False)
    _shift(src / NAME, 3600)


def _st_restored(src, jf):          # 4. another version put back, an older date
    _tiff(src / NAME, 5, False)
    _shift(src / NAME, -86400)


def _st_src_gone(src, jf):          # 5. the photo deleted by hand; its JXL stays
    (src / NAME).unlink()
    (src / "c.tif").unlink(missing_ok=True)


def _st_src_jxl_gone(src, jf):      # 6. the photo and its JXL deleted by hand
    (src / NAME).unlink()
    (jf / NAME).with_suffix(".jxl").unlink()


def _st_copy_gone(src, jf):         # 7. the copy deleted by hand
    (jf / NAME).unlink()


def _st_other_file(src, jf):        # 8. another photo put at the copy's name
    (jf / NAME).unlink()
    _tiff(jf / NAME, 99, False)


def _st_ledger_gone(src, jf):       # 9. the record deleted (or a restore without it)
    (jf / LEDGER).unlink()


STATES = {"none": _st_none, "untouched": _st_untouched, "edited": _st_edited,
          "resaved": _st_resaved, "resaved_flat": _st_resaved_flat,
          "restored": _st_restored, "src_gone": _st_src_gone,
          "src_jxl_gone": _st_src_jxl_gone, "copy_gone": _st_copy_gone,
          "other_file": _st_other_file, "ledger_gone": _st_ledger_gone,
          "F_untouched": _st_untouched, "F_src_gone": _st_src_gone}


def _jobs(root, base):
    """The 17 jobs of the re-plan. Columns: A = the layout that sent (modes 6,
    7 and 8 over 16B_JXL's own output), B = another layout (mode 6 into
    JXL_B, mode 2 into one folder, mode 5), C = mode 3, D = mode 8."""
    return {
        "m6": [root, "--mode", "6"],
        "m6-sync": [root, "--mode", "6", "--sync"],
        "m6-ow": [root, "--mode", "6", "--overwrite"],
        "m6-cmp": [root, "--mode", "6", "--sync"] + CMP,
        "m6-cmp-del": [root, "--mode", "6", "--sync", "--delete-skipped"] + CMP + DEL,
        "m6-list-del": [root, "--mode", "6", "--sync", "--delete-skipped"] + DEL,
        "m6-otherdir": [root, "--mode", "6", "--export-jxl-folder", "JXL_B"],
        "m6-otherdir-cmp-del": [root, "--mode", "6", "--export-jxl-folder", "JXL_B",
                                "--sync", "--delete-skipped"] + CMP + DEL,
        "m2-out": [root, base / "ALL_JXL", "--mode", "2"],
        "m2-in": [root, root / "JXL2", "--mode", "2"],
        "m5": [root, "--mode", "5"],
        "m3": [root, "--mode", "3"],
        "m7": [root, "--mode", "7"],
        "m7-sub": [root, "--mode", "7", "--export-subfolder", "TIFF16"],
        "m8": [root, "--mode", "8"],
        "m8-del": [root, "--mode", "8", "--sync", "--delete-skipped"] + DEL,
        "m6-dry": [root, "--mode", "6", "--dry-run"] + CMP,
    }


JOBS = list(_jobs(Path("r"), Path("b")))
DELETING = {"m6-cmp-del", "m6-list-del", "m6-otherdir-cmp-del", "m8-del"}
COLUMN_A = {"m6", "m6-sync", "m6-ow", "m6-cmp", "m6-cmp-del", "m6-list-del", "m7",
            "m8", "m8-del", "m6-dry"}


def _short(base, p):
    return str(Path(p).relative_to(base)).replace(HOSTILE, "H")


def _files(base):
    return {_short(base, p): _md5(p) for p in Path(base).rglob("*")
            if p.is_file() and "_t" not in p.relative_to(base).parts}


def _skip(rel):
    n = Path(rel).name
    return n in ("jxlphoto_not_perfect.txt", LEDGER) or n.endswith(".lock")


def _make(tmp_path, state):
    base = tmp_path / "w"
    root = base / HOSTILE
    src = root / "_EXPORT" / "TIFF16"
    jf = root / "_EXPORT" / "16B_JXL"
    _tiff(src / NAME, 1, True)                  # class B: layers
    _tiff(src / PERFECT, 2, False)              # perfect
    if state.startswith("F_"):
        _cmyk(src / "c.tif")                    # class F: no JXL
    for p in src.iterdir():
        _shift(p, -7200)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6",
                    *([] if state == "none" else CMP))
    assert rc == (1 if state.startswith("F_") else 0), text[-3000:]
    if state != "none":
        assert (jf / NAME).is_file(), text[-3000:]
    STATES[state](src, jf)
    return base, root, src, jf


def _cell(tmp_path, state, job):
    """One cell: (rc, text, observed), observed = the JXLs added or changed,
    the other files gone, added or changed, the recorded files left out."""
    base, root, src, jf = _make(tmp_path, state)
    before = _files(base)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *_jobs(root, base)[job])
    after = _files(base)
    changed = {k for k in after if k in before and after[k] != before[k]}
    added = set(after) - set(before)
    gone = set(before) - set(after)
    jxl = sorted(k for k in added | changed if k.lower().endswith(".jxl"))
    other_added = sorted(k for k in added if not k.lower().endswith(".jxl") and not _skip(k))
    other_gone = sorted(k for k in gone if not _skip(k))
    other_changed = sorted(k for k in changed if not k.lower().endswith(".jxl")
                           and not _skip(k))
    left = sorted(_short(base, m.group(1)) for m in
                  re.finditer(r"Left out: (.+?) -- ", text))
    return rc, text, {"jxl": jxl, "added": other_added, "gone": other_gone,
                      "changed": other_changed, "left": left, "base": base}


# The exit code and the JXLs written, per cell, as measured on 2.31.2-dev4 and
# read against the re-plan's table (3.2, 3.3): see _GOLDEN_NOTES. Paths are
# relative to the scratch folder, H = the hostile event folder.
_E = "H\\_EXPORT\\"
_A, _P = "a [1] 50%off.jxl", "p [1].jxl"


R6_JOBS = {"m6", "m6-sync", "m6-ow", "m6-cmp", "m6-cmp-del", "m6-list-del", "m7", "m6-dry"}


def _golden(state, job):
    """(rc, sorted JXLs added or changed) the cell must give."""
    if state == "ledger_gone" and job in R6_JOBS:
        return _golden("untouched", job)        # R6: the copy left out, as with its record
    f = state.startswith("F_")
    gone = state in ("src_gone", "F_src_gone")
    rc = 1 if f else 0
    if f and job == "m6-dry":
        rc = 0
    if state == "F_src_gone" and job == "m7-sub":
        rc = 0                                  # no CMYK left in TIFF16
    # The photo's JXLs per job: (P converted or redone?) and Q.
    photo_redone = state in ("resaved", "resaved_flat")     # newer than its JXL
    a_out = {"m6-otherdir": "JXL_B", "m6-otherdir-cmp-del": "JXL_B", "m2-out": "ALL_JXL",
             "m2-in": "JXL2", "m5": "JXL_16bits"}
    jx = set()
    if job in a_out:
        folder = a_out[job]
        pre = "ALL_JXL\\" if folder == "ALL_JXL" else (
            "H\\JXL2\\" if folder == "JXL2" else _E + folder + "\\")
        jx |= {pre + _A, pre + _P}
    elif job == "m3":
        jx |= {_E + "TIFF16\\JXL_16bits\\" + _P}
        jx.add(_E + ("16B_JXL\\JXL_16bits\\" if gone or state == "src_jxl_gone"
                     else "TIFF16\\JXL_16bits\\") + _A)
    elif job in ("m8", "m8-del"):
        jx.add(_E + "TIFF16\\" + _P)
        if not gone and state != "src_jxl_gone":
            jx.add(_E + "TIFF16\\" + _A)
    elif job == "m6-ow":
        jx.add(_E + "16B_JXL\\" + _P)
        if not gone:
            jx.add(_E + "16B_JXL\\" + _A)
    elif job in ("m6", "m6-sync", "m6-cmp", "m6-cmp-del", "m6-list-del", "m7", "m7-sub"):
        if photo_redone:
            jx.add(_E + "16B_JXL\\" + _A)
    if state == "src_jxl_gone" and job not in ("m7-sub", "m6-dry") and job not in a_out \
            and job != "m3":
        jx.add(_E + "16B_JXL\\" + _A)           # R2: the copy is the photo now
    if job == "m6-dry":
        jx = set()
    if state == "ledger_gone":
        if job in ("m3", "m8", "m8-del"):
            jx = ({_E + "16B_JXL\\JXL_16bits\\" + _A, _E + "TIFF16\\JXL_16bits\\" + _A,
                   _E + "TIFF16\\JXL_16bits\\" + _P} if job == "m3"
                  else {_E + "TIFF16\\" + _A, _E + "TIFF16\\" + _P})
        elif job == "m7-sub":
            jx = set()
        else:
            rc, jx = 2, set()                   # another layout: dev2's duplicate stop
    return rc, sorted(jx)


def _expected_gone(state, job):
    """The sources a cell's delete gate removes: the perfect photo, and the
    layered one only once it is perfect and newer than its JXL (or written
    again in another layout). Never a copy, never the CMYK."""
    if job not in DELETING:
        return []
    if state == "ledger_gone" and job not in R6_JOBS and job != "m8-del":
        return []                               # stopped before any delete
    out = [_E + "TIFF16\\" + PERFECT]
    if state == "resaved_flat" or (state == "restored"
                                   and job in ("m6-otherdir-cmp-del", "m8-del")):
        out.append(_E + "TIFF16\\" + NAME)
    return sorted(out)


def _expected_left(state, job):
    """The recorded files R1 and R2 leave out of the cell's run."""
    copy = _E + "16B_JXL\\" + NAME
    if state == "ledger_gone":
        return [copy] if job in R6_JOBS else []  # R6: only in its own output's folder
    if state in ("none", "copy_gone") or job == "m7-sub":
        return []
    if state in ("src_gone", "F_src_gone"):
        # R2: left out while a file is at its output in THIS job.
        return [copy] if job in COLUMN_A else []
    if state == "src_jxl_gone":
        return []                               # nothing at its output: the photo
    out = [copy]
    if state == "F_untouched":
        out.append(_E + "16B_JXL\\c.tif")
    return sorted(out)


@needs_tools
@pytest.mark.parametrize("job", JOBS)
@pytest.mark.parametrize("state", list(STATES))
def test_the_table_of_the_encoder(tmp_path, state, job):
    """Every cell of the re-plan's table 3.2/3.3: the exit code, the JXLs
    written, the files R1/R2 leave out, and no file that is not a JXL
    changes or goes but a perfect photo the gate deletes; a file added is an
    original this run sent (recorded in its folder's ledger)."""
    rc, text, got = _cell(tmp_path, state, job)
    want_rc, want_jxl = _golden(state, job)
    assert "Traceback (most recent call last)" not in text, text[-3000:]
    assert (rc, got["jxl"]) == (want_rc, want_jxl), text[-4000:]
    assert got["gone"] == _expected_gone(state, job), (got["gone"], text[-3000:])
    assert got["changed"] == [], (got["changed"], text[-3000:])
    for rel in got["added"]:
        p = got["base"] / rel.replace("H\\", HOSTILE + "\\", 1)
        led = (p.parent / LEDGER).read_text(encoding="utf-8")
        assert any(ln.split(" | ")[0] == p.name for ln in led.splitlines()), (rel, led)
    assert sorted(set(got["left"])) == _expected_left(state, job), (got["left"],
                                                                     text[-3000:])
    if state != "ledger_gone" or job in R6_JOBS:
        assert "Duplicate output destination" not in text, text[-3000:]
        assert "REFUSING" not in text, text[-3000:]
    for bad in FORBIDDEN:
        assert bad not in text, (bad, text[-3000:])


# ------------------------------------------------ the photo there, not a source
_NIR_FLAGS = {"plain": [], "overwrite": ["--overwrite"],
              "sync-del": ["--sync", "--delete-source", "--delete-skipped",
                           "--delete-confirm-off"],
              "cmp-ow-del": CMP + ["--overwrite", "--delete-source", "--delete-confirm-off"]}


@needs_tools
@pytest.mark.parametrize("flags", list(_NIR_FLAGS))
@pytest.mark.parametrize("job", ["m6-excluded", "m0-jxl-folder", "m8", "the copy alone"])
def test_a_copy_whose_photo_is_no_source_of_the_run(tmp_path, job, flags):
    """An independent review's rows: state 1 (the copy untouched, its photo
    there) in runs that do not take the photo -- mode 6 with TIFF16
    excluded, mode 0 over the JXL folder, the copy alone as the input -- and
    mode 8 over the tree. 347b37a: REFUSING ... belongs to a DIFFERENT file,
    exit 1, with --overwrite or a delete. Now: exit 0, the copy left out
    with an INFO line, nothing in the JXL folder changes, the photo stays.
    The copy alone is a one-file run: its line is a WARNING that says no
    output is written for it on purpose (2.31.2-dev5, m2 of the round 127R
    check: the run said nothing a caller could read)."""
    base, root, src, jf = _make(tmp_path, "untouched")
    copy = jf / NAME
    args = {"m6-excluded": [root, "--mode", "6", "--exclude-folders", "TIFF16"],
            "m0-jxl-folder": [jf, "--mode", "0"],
            "m8": [root, "--mode", "8"],
            "the copy alone": [copy, "--mode", "0"]}[job] + _NIR_FLAGS[flags]
    keep = {p.name: _md5(p) for p in jf.iterdir() if not _skip(p.name)}
    photo = _md5(src / NAME)
    for _ in range(2):
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args)
        assert rc == 0 and "REFUSING" not in text, text[-3000:]
        line = [ln for ln in text.splitlines() if "Left out: " + str(copy) in ln]
        if job == "the copy alone":
            assert line and "| WARNING |" in line[0] and "the one file this run was given" \
                in line[0], text[-3000:]
        else:
            assert line and "| INFO |" in line[0], text[-3000:]
        assert {p.name: _md5(p) for p in jf.iterdir() if not _skip(p.name)} == keep
        assert _md5(src / NAME) == photo


# ------------------------------------------------ state 6 at its second run
@needs_tools
@pytest.mark.parametrize("job", ["m6", "m6-ow", "m6-cmp-del", "m6-list-del", "m7", "m8"])
def test_state_6_becomes_state_5_at_the_second_run(tmp_path, job):
    """The photo and its JXL deleted by hand: the first run converts the copy
    (R2: it is the photo); from the second run on a JXL is at its output, so
    it is left out (rc 0), nothing is deleted, --overwrite does not redo
    that JXL (a known limit until the move round), and no line says which
    bytes that JXL was made from (no mark is read)."""
    base, root, src, jf = _make(tmp_path, "src_jxl_gone")
    copy, jxl = jf / NAME, (jf / NAME).with_suffix(".jxl")
    args = _jobs(root, base)[job]
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args)
    assert rc == 0 and jxl.is_file(), text[-3000:]
    h, hj = _md5(copy), _md5(jxl)
    for _ in range(2):
        rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args)
        assert rc == 0 and "REFUSING" not in text, text[-3000:]
        line = [ln for ln in text.splitlines() if "Left out: " + str(copy) in ln]
        assert line and "no longer there" in line[0], text[-3000:]
        assert "made from" not in line[0] and "give it another name" in line[0], line
        assert _md5(copy) == h and _md5(jxl) == hj, text[-3000:]


# ------------------------------------------------ the date on a coarse volume
def test_a_copy_whose_date_was_rounded_to_2_s_stays_untouched(tmp_path, monkeypatch):
    """exFAT, FAT and many NAS keep a date to 2 s: a copy born there has its
    date rounded. It is still the untouched copy (INFO, not the WARNING of
    a changed one); 3 s apart it is the WARNING, whose words never say the
    bytes changed -- only that the size or date differ from the record."""
    enc = _load("jxl_tiff_encoder")
    com = enc._common
    enc._reset_not_perfect()
    a = tmp_path / HOSTILE / "TIFF16" / NAME
    a.parent.mkdir(parents=True)
    a.write_bytes(b"p" * 900)
    os.utime(a, ns=(1_700_000_001_300_000_000, 1_700_000_001_300_000_000))
    d = tmp_path / HOSTILE / "16B_JXL"
    d.mkdir()
    shutil.copy2(a, d / NAME)
    com._ledger_update(d, NAME, entry={"name": NAME, "size": 900, "md5": _md5(a),
                                       "how": "copied", "source": str(a)})
    os.utime(d / NAME, ns=(1_700_000_002_000_000_000, 1_700_000_002_000_000_000))
    infos, warns = [], []
    monkeypatch.setattr(enc.logger, "info", lambda m, *x, **k: infos.append(m))
    monkeypatch.setattr(enc.logger, "warning", lambda m, *x, **k: warns.append(m))
    where = lambda s_: d / "a [1] 50%off.jxl"
    assert com._drop_sent_originals(enc._G, [a, d / NAME], where) == [a]
    assert any("Left out: " + str(d / NAME) in m for m in infos) and not warns, (infos, warns)
    os.utime(d / NAME, ns=(1_700_000_004_400_000_000, 1_700_000_004_400_000_000))
    infos.clear()
    assert com._drop_sent_originals(enc._G, [a, d / NAME], where) == [a]
    assert warns and "size or date differ from the record" in warns[0], warns
    assert "bytes" not in warns[0].split(" -- ", 1)[1], warns
    enc._reset_not_perfect()


# ------------------------------------------------ the words
def test_the_words_give_one_advice_and_never_a_forbidden_one(tmp_path, monkeypatch):
    """Every kind R1 and R2 say: the INFO of an untouched copy carries no
    advice; every other names the facts and "give it another name"; none
    says delete, move it out, remove the JXL or keep the one you want, nor
    which bytes a file holds; each one but the untouched copy is listed."""
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, enc._G
    lines = []
    monkeypatch.setattr(enc.logger, "info", lambda m, *x, **k: lines.append(("I", m)))
    monkeypatch.setattr(enc.logger, "warning", lambda m, *x, **k: lines.append(("W", m)))
    for kind, level in (("copy", "I"), ("gone", "I"), ("other", "W"), ("gone_other", "W")):
        enc._reset_not_perfect()
        lines.clear()
        com._note_recorded_original(g, tmp_path / "c [1].tif", tmp_path / "p [1].tif", kind,
                                    tmp_path / "p [1].jxl")
        assert len(lines) == 1 and lines[0][0] == level, (kind, lines)
        text = lines[0][1]
        listed = [e["reason"] for e in g._NOT_PERFECT.values()]
        for t in [text] + listed:
            for bad in FORBIDDEN + ("delete", "made from", "the same bytes"):
                assert bad not in t, (kind, bad, t)
        assert ("give it another name" in text) == (kind != "copy"), (kind, text)
        assert bool(listed) == (kind != "copy"), (kind, listed)
    enc._reset_not_perfect()


def test_no_forbidden_advice_in_the_code_nor_the_docs():
    """The re-plan's words test: the advice phrases the checks found unsafe
    are nowhere in the scripts' messages, the guide of the complete
    destination nor upgrading.md (the bug tracker quotes them as records)."""
    texts = {p.name: p.read_text(encoding="utf-8") for p in
             [SCRIPTS / "jxl_photo_common.py", SCRIPTS / "jxl_tiff_encoder.py",
              SCRIPTS / "jxl_jpeg_transcoder.py"]}
    if SCRIPTS == REPO:
        for doc in ("guide_complete_destination.md", "upgrading.md"):
            texts[doc] = (REPO / "docs" / doc).read_text(encoding="utf-8")
    for name, t in texts.items():
        body = t.replace('nor "keep the one you want"', "")   # the rule's own comment
        for bad in ("keep the one you want", "move it out of the JXL folder",
                    "move this file out", "remove the old JXL", "never put it back",
                    "check it before you delete it"):
            assert bad not in body, (name, bad)


# ------------------------------------------------ plan = run
@pytest.mark.parametrize("state", ["untouched", "edited", "resaved", "restored",
                                   "src_gone", "src_jxl_gone", "other_file", "same size"])
def test_the_plan_takes_the_sources_the_run_takes(tmp_path, state):
    """The wizard's plan (no reads) and the run decide with the same data:
    the same list of sources in every state, also for an edit of the same
    size (347b37a: the plan compared sizes, the run read the bytes)."""
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, enc._G
    root = tmp_path / HOSTILE
    src = root / "_EXPORT" / "TIFF16"
    jf = root / "_EXPORT" / "16B_JXL"
    src.mkdir(parents=True)
    jf.mkdir(parents=True)
    (src / NAME).write_bytes(b"v1" * 500)
    shutil.copy2(src / NAME, jf / NAME)
    com._ledger_update(jf, NAME, entry={"name": NAME, "size": 1000, "md5": _md5(src / NAME),
                                        "how": "copied", "source": str(src / NAME)})
    jxl = jf / "a [1] 50%off.jxl"
    jxl.write_bytes(b"JXL")
    if state in ("edited", "same size"):
        b = bytearray((jf / NAME).read_bytes())
        b[10] ^= 1
        st = os.stat(jf / NAME)
        (jf / NAME).write_bytes(bytes(b))
        if state == "same size":
            os.utime(jf / NAME, ns=(st.st_atime_ns, st.st_mtime_ns))
    elif state == "resaved":
        (src / NAME).write_bytes(b"v2" * 500)
    elif state == "restored":
        (src / NAME).write_bytes(b"v0" * 400)
        _shift(src / NAME, -86400)
    elif state == "src_gone":
        (src / NAME).unlink()
    elif state == "src_jxl_gone":
        (src / NAME).unlink()
        jxl.unlink()
    elif state == "other_file":
        (jf / NAME).write_bytes(b"another photo " * 90)
    sources = [p for p in (src / NAME, jf / NAME) if p.exists()]
    where = lambda s_: jxl
    enc._reset_not_perfect()
    plan = com._drop_sent_originals(g, sources, where, read=False)
    run = com._drop_sent_originals(g, sources, where, read=True)
    assert plan == run, (plan, run)
    enc._reset_not_perfect()


# ------------------------------------------------ the transcoder
def _png(path, seed, private=True):
    import io
    import struct
    import zlib
    from PIL import Image
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:120, 0:160]
    base = np.stack([x * 1.5 + 10 * seed, y * 2.0, (x + y) * 0.7], -1)
    img = np.clip(base + rng.normal(0, 2, base.shape), 0, 255).astype(np.uint8)
    b = io.BytesIO()
    Image.fromarray(img, "RGB").save(b, "PNG")
    d = b.getvalue()
    if private:                                 # a private chunk: class A
        i = d.index(b"IDAT") - 4
        body = b"private data of another program"
        chunk = struct.pack(">I", len(body)) + b"prVt" + body
        chunk += struct.pack(">I", zlib.crc32(b"prVt" + body) & 0xFFFFFFFF)
        d = d[:i] + chunk + d[i:]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(d)
    return path


def _trn_tree(tmp_path, kind):
    base = tmp_path / "w"
    root = base / HOSTILE
    src = root / "_EXPORT" / "JPEG"
    jf = root / "_EXPORT" / "JXL_jpeg"
    name = "gm [1] 50%.jpg" if kind == "gainmap" else "pv [1] 50%.png"
    if kind == "gainmap":
        src.mkdir(parents=True)
        shutil.copyfile(GAIN, src / name)
        route, choice = ["--force-convert", "--distance", "1"], CMP
    else:
        _png(src / name, 3)
        route, choice = [], ["--on-imperfect", "all"]
    _shift(src / name, -7200)
    rc, text = _run(tmp_path, "jxl_jpeg_transcoder.py", root, "--mode", "6", *route, *choice)
    assert rc == 0 and (jf / name).is_file(), text[-3000:]
    return base, root, src, jf, name, route


@needs_tools
@pytest.mark.parametrize("job", ["same", "other", "auto"])
@pytest.mark.parametrize("state", ["untouched", "edited", "resaved", "restored",
                                   "src_gone", "src_jxl_gone"])
@pytest.mark.parametrize("kind", ["gainmap", "png"])
def test_the_table_of_the_transcoder(tmp_path, kind, state, job):
    """The transcoder's copies (a gain-map JPEG, lossy route, `complete`; a
    PNG with a private chunk, `all`), states 1 to 6, in the layout that sent
    (mode 6), another one (mode 2 into a folder outside the tree; 347b37a:
    Duplicate output destination, exit 2, state 1) and the auto route. Exit
    0, never the duplicate stop, the copy never changes; R1 leaves it out
    while its photo is there, R2 while a file is at its output."""
    if kind == "gainmap" and not GAIN.is_file():
        pytest.skip("needs the owner's fixtures (JXLPHOTO_FIXTURES)")
    base, root, src, jf, name, route = _trn_tree(tmp_path, kind)
    copy, photo = jf / name, src / name
    out_jxl = copy.with_suffix(".jxl")
    if state == "edited":
        d = copy.read_bytes()
        copy.write_bytes(d[:2] + b"\xff\xfe\x00\x08edited" + d[2:]) if kind == "gainmap" \
            else copy.write_bytes(d + b"\x00")
    elif state == "resaved":
        if kind == "gainmap":                   # data after the last image
            photo.write_bytes(photo.read_bytes() + b"\x00" * 16)
        else:
            _png(photo, 4)
        _shift(photo, 3600)
    elif state == "restored":
        if kind == "gainmap":
            photo.write_bytes(photo.read_bytes() + b"\x00" * 8)
        else:
            _png(photo, 5)
        _shift(photo, -86400)
    elif state == "src_gone":
        photo.unlink()
    elif state == "src_jxl_gone":
        photo.unlink()
        out_jxl.unlink()
    h = _md5(copy)
    args = {"same": [root, "--mode", "6", *route],
            "other": [root, base / "ALL", "--mode", "2", *route],
            "auto": [root, "--mode", "6"]}[job]
    rc, text = _run(tmp_path, "jxl_jpeg_transcoder.py", *args)
    assert "Traceback (most recent call last)" not in text, text[-3000:]
    assert rc == 0 and "Duplicate output destination" not in text, text[-3000:]
    assert "REFUSING" not in text, text[-3000:]
    assert _md5(copy) == h
    left = "Left out: " + str(copy) in text
    if state in ("src_gone", "src_jxl_gone"):
        here = job in ("same", "auto") and state == "src_gone"
        assert left == here, text[-3000:]
    else:
        assert left, text[-3000:]
    for bad in FORBIDDEN:
        assert bad not in text, (bad, text[-3000:])


# ------------------------------------------------ the owner's chain
def _cmyk_jpeg(path):
    from PIL import Image
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:64, 0:96]
    img = np.stack([x * 2, y * 3, x + y, x * 0 + 20], -1).astype(np.uint8)
    Image.fromarray(img, "CMYK").save(path, quality=90)
    return path


@needs_tools
def test_the_owners_chain_never_takes_a_sent_original(tmp_path):
    """The owner's pipeline (one layout per tree), through jxl_photo.py
    --run-preset and manifests (mode 99): MASTERS (the encoder, mode 7,
    TIFF16 -> 16B_JXL, --sync) with `--on-imperfect complete` and the
    overwrite guard on (a run that sends refuses it off), then SRGB and
    MOBILE (the recompressor, mode 7, 16B_JXL -> sRGB -> JXL_mobile); and
    JPEG (the transcoder, mode 2, JPG_only -> JXL_jpeg, a CMYK JPEG cjxl
    cannot read: no JXL, its original sent) then JPEG_MOBILE (the
    recompressor, mode 2). The sent TIFF and JPEG are never picked up, never
    converted, never counted; MASTERS and JPEG again: exit 0, nothing
    changes."""
    lib = tmp_path / "lib [1]"
    ev = lib / "2025" / HOSTILE
    tif = ev / "_EXPORT" / "TIFF16"
    _tiff(tif / NAME, 1, True)
    _tiff(tif / PERFECT, 2, False)
    jpg_in = ev / "_EXPORT" / "JPG_only"
    jpg_out = ev / "_EXPORT" / "JXL_jpeg"
    _cmyk_jpeg(jpg_in / "cmyk [1] 50%.jpg")
    from PIL import Image
    Image.fromarray(np.full((48, 64, 3), 120, np.uint8)).save(jpg_in / "plain [2].jpg",
                                                                quality=90)
    home = tmp_path / "home [h]"
    home.mkdir()
    man = tmp_path / "manifests"
    man.mkdir()
    Y = '"%s"' % (lib / "2025")          # the scratch folder may hold a comma

    def csv(name, header, row):
        p = man / name
        p.write_text("\ufeff" + header + "\n" + row + "\n", encoding="utf-8")
        return str(p)

    common = {"last_input_dir": str(lib), "last_output_mode": "99", "last_workers": 2,
              "last_effort": 3, "last_use_ram": True}
    rec = {"last_origin_format": "jxl", "last_dest_format": "jxl",
           "last_conversion_type": "jxl_recompress", "last_overwrite_guard": False,
           "last_advanced_options": {"overwrite": False, "sync": True,
                                     "on_downgrade": "skip", "on_regeneration": "convert"}}
    presets = {
        "MASTERS": {**common, "last_distance": 0.05, "last_origin_format": "tiff",
                    "last_dest_format": "jxl", "last_conversion_type": "jxl_tiff_encoder",
                    "last_overwrite_guard": True,
                    "last_advanced_options": {"overwrite": False, "sync": True,
                                              "on_imperfect": "complete"},
                    "last_manifest_path": csv(
                        "m1.csv", "Source,Destination,Mode,Direction,ExportSubfolder,"
                        "ExportJxlFolder", f"{Y},,7,tiff2jxl,TIFF16,16B_JXL")},
        "SRGB": {**common, **rec, "last_distance": 0.7, "last_manifest_path": csv(
            "m2.csv", "Source,Destination,Mode,Direction,OutputICC,Resize,Sharpen,RenameFrom,"
            "RenameTo,ExportSubfolder,ExportJxlFolder", f"{Y},,7,jxl2jxl,sRGB,,,,,16B_JXL,sRGB")},
        "MOBILE": {**common, **rec, "last_distance": 1.0, "last_manifest_path": csv(
            "m3.csv", "Source,Destination,Mode,Direction,OutputICC,Resize,Sharpen,RenameFrom,"
            "RenameTo,ExportSubfolder,ExportJxlFolder",
            f"{Y},,7,jxl2jxl,sRGB,long:32,screen,,,sRGB,JXL_mobile")},
        "JPEG": {**common, "last_origin_format": "jpeg", "last_dest_format": "jxl",
                 "last_conversion_type": "transcode_lossless", "last_overwrite_guard": True,
                 "last_advanced_options": {"overwrite": False, "sync": True,
                                           "on_imperfect": "complete"},
                 "last_manifest_path": csv("m4.csv", "Source,Destination,Mode,Direction",
                                           f'"{jpg_in}","{jpg_out}",2,jpeg2jxl')},
        "JPEG_MOBILE": {**common, **rec, "last_distance": 1.0,
                        "last_advanced_options": {**rec["last_advanced_options"],
                                                  "jbrd_policy": "convert"},
                        "last_manifest_path": csv(
            "m5.csv", "Source,Destination,Mode,Direction,OutputICC,Resize,Sharpen",
            '"%s","%s",2,jxl2jxl,sRGB,long:32,screen' % (jpg_out, ev / "_EXPORT" / "JXL_mobile"))},
    }
    (home / ".jxl_tools_config.json").write_text(
        json.dumps({"presets": presets, "dependencies_checked": False}, ensure_ascii=False),
        encoding="utf-8")
    env = _env(tmp_path, USERPROFILE=str(home), HOME=str(home))

    def preset(name):
        r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_photo.py"), "--run-preset", name],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=900, env=env, stdin=subprocess.DEVNULL, cwd=str(tmp_path))
        out = r.stdout + r.stderr
        assert "Traceback (most recent call last)" not in out, out[-3000:]
        return r.returncode, out

    rc, out = preset("MASTERS")
    sent_tif = ev / "_EXPORT" / "16B_JXL" / NAME
    assert rc == 0 and sent_tif.is_file(), out[-3000:]
    rc, out = preset("JPEG")
    sent_jpg = jpg_out / "cmyk [1] 50%.jpg"
    assert sent_jpg.is_file(), out[-3000:]
    outs = {"JPEG": out}
    for name in ("SRGB", "MOBILE", "JPEG_MOBILE"):
        rc, out = preset(name)
        outs[name] = out
        assert rc == 0, (name, out[-3000:])
        assert NAME not in out and "cmyk [1] 50%" not in out, (name, out[-3000:])
    for folder in ("sRGB", "JXL_mobile"):
        names = sorted(p.name for p in (ev / "_EXPORT" / folder).iterdir()
                       if p.suffix.lower() == ".jxl")
        assert names == ["a [1] 50%off.jxl", "p [1].jxl"] or folder == "JXL_mobile", names
    mobile = sorted(p.name for p in (ev / "_EXPORT" / "JXL_mobile").rglob("*.jxl"))
    assert mobile == ["a [1] 50%off.jxl", "p [1].jxl", "plain [2].jxl"], (
        mobile, outs["JPEG"][-2500:], outs["JPEG_MOBILE"][-2500:])
    assert not any(p.suffix.lower() in (".tif", ".jpg") for p in
                   (ev / "_EXPORT" / "sRGB").iterdir())
    before = {str(p): _md5(p) for p in ev.rglob("*") if p.is_file() and not _skip(p.name)}
    for name in ("MASTERS", "JPEG", "SRGB", "MOBILE", "JPEG_MOBILE"):
        rc, out = preset(name)
        assert rc == (1 if name == "JPEG" else 0), (name, out[-3000:])   # the CMYK: no JXL
        assert "Duplicate output destination" not in out and "REFUSING" not in out, out[-3000:]
    after = {str(p): _md5(p) for p in ev.rglob("*") if p.is_file() and not _skip(p.name)}
    assert after == before


# ------------------------------------------------ no whole-file read to decide
_COUNTING = RUN + r'''
import importlib.util, sys
scripts, log, script, *argv = sys.argv[1:]
spec = importlib.util.spec_from_file_location("jxl_photo_common", scripts + "/jxl_photo_common.py")
mod = importlib.util.module_from_spec(spec)
sys.modules["jxl_photo_common"] = mod
spec.loader.exec_module(mod)
def counted(name):
    real = getattr(mod, name)
    def f(path, *a, **k):
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(name + "\t" + str(path) + "\n")
        return real(path, *a, **k)
    setattr(mod, name, f)
counted("md5_of_file")
sys.argv = [scripts + "/" + script, *argv]
run_script(sys.argv[0])
'''


@needs_tools
def test_no_copy_nor_photo_is_read_whole_to_decide(tmp_path):
    """The re-plan's cost (its rp_reads.py method): every run read each sent
    original and its photo whole -- once each in a plain run, the copy 4
    times and the photo 3 with `complete` (a 200 MB TIFF: 1.4 GB per photo
    per run). Now no whole read of either when nothing changed: a plain
    --sync, a `complete` --sync and a deleting one (the reads that protect --
    a new copy's check, R4 before it removes -- happen only when there is
    something to copy or to remove)."""
    root = tmp_path / HOSTILE
    src = root / "_EXPORT" / "TIFF16"
    jf = root / "_EXPORT" / "16B_JXL"
    for i in range(3):
        _tiff(src / f"L{i} [1].tif", 10 + i, True)
    _tiff(src / PERFECT, 2, False)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", *CMP)
    assert rc == 0 and len([p for p in jf.glob("L*.tif")]) == 3, text[-3000:]
    wrapper = tmp_path / "counting.py"
    wrapper.write_text(_COUNTING, encoding="utf-8")
    for extra in (["--sync"], ["--sync", *CMP],
                  ["--sync", "--delete-skipped", *CMP, *DEL]):
        log = tmp_path / "reads.log"
        log.unlink(missing_ok=True)
        r = subprocess.run([sys.executable, str(wrapper), str(SCRIPTS), str(log),
                            "jxl_tiff_encoder.py", str(root), "--mode", "6", *extra],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=900, env=_env(tmp_path),
                           stdin=subprocess.DEVNULL)
        out = r.stdout + r.stderr
        assert r.returncode == 0, out[-3000:]
        assert "ORIGINAL NOT SENT" not in out, out[-3000:]
        if CMP[1] in extra:
            assert out.count("ORIGINAL ALREADY THERE") == 3, out[-3000:]
        reads = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        mine = [ln for ln in reads if Path(ln.split("\t", 1)[1]).name.startswith("L")]
        assert mine == [], (extra, mine)


def test_already_there_by_stat_and_any_difference_reads_the_bytes(tmp_path, monkeypatch):
    """_send_decide's "already there": from the record, the size and the
    date alone (a date rounded to 2 s too); any difference takes the byte
    path of before -- "already there" when the bytes are the same, never
    "not sent" for that alone."""
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, enc._G
    enc._SEND_STATE.clear()
    enc._SEND_STATE.update(classes=com._send_classes("complete"), sources={},
                           counts={k: 0 for k in com._SEND_STATUSES}, choice="complete")
    root = tmp_path / HOSTILE
    a = root / "_EXPORT" / "TIFF16" / NAME
    a.parent.mkdir(parents=True)
    a.write_bytes(b"photo" * 300)
    out = root / "_EXPORT" / "16B_JXL" / "a [1] 50%off.jxl"
    out.parent.mkdir(parents=True)
    out.write_bytes(b"JXL")
    monkeypatch.setattr(enc, "_planned_output", lambda s, args: out, raising=False)
    enc._SEND_STATE["args"] = enc.build_parser().parse_args([str(root), "--mode", "6"])
    assert com._send_original(g, a, out.parent / NAME)[0] == "copied"
    reads = []
    real = com.md5_of_file
    monkeypatch.setattr(com, "md5_of_file", lambda p, *x, **k: (reads.append(p), real(p))[1])
    B = {com.NP_PICTURE}
    assert com._send_decide(g, a, out, B, [], False)[0] == "there" and reads == []
    copy = out.parent / NAME
    st = os.stat(a)
    os.utime(copy, ns=(st.st_atime_ns, st.st_mtime_ns - st.st_mtime_ns % 2_000_000_000))
    assert com._send_decide(g, a, out, B, [], False)[0] == "there" and reads == []
    os.utime(copy, ns=(st.st_atime_ns, st.st_mtime_ns - 5_000_000_000))   # date apart
    status, words = com._send_decide(g, a, out, B, [], False)
    assert status == "there" and reads, (status, words)                   # the byte path
    enc._SEND_STATE.clear()


# ------------------------------------------------ R6: the lost record
def _r6_tree(tmp_path, data=b"photo" * 400):
    root = tmp_path / HOSTILE
    a = root / "_EXPORT" / "TIFF16" / NAME
    a.parent.mkdir(parents=True)
    a.write_bytes(data)
    d = root / "_EXPORT" / "16B_JXL"
    d.mkdir(parents=True)
    shutil.copy2(a, d / NAME)
    return root, a, d / NAME, d / "a [1] 50%off.jxl"


def test_r6_the_twin_of_a_lost_record_in_its_output_folder(tmp_path):
    """R6 (the owner's yes to the re-plan's question 3): no record, a file in
    the folder of its own output, the same bytes as the one other source of
    that output: left out (the plan by its size, the run by its bytes)."""
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, enc._G
    root, a, copy, jxl = _r6_tree(tmp_path)
    where = lambda s_: jxl
    assert com._drop_sent_originals(g, [a, copy], where) == [a]
    assert com._drop_sent_originals(g, [a, copy], where, read=False) == [a]


def test_r6_every_other_shape_stops_as_before(tmp_path):
    """Every shape R6 does not name keeps v2.31.2-dev2's duplicate stop: no
    file in the output's folder; three sources of one output; a file a
    record names (here a "moved" line of an older build); the same size and
    other bytes (the plan leaves it out by its size, the run keeps it and
    stops: accepted)."""
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, enc._G
    root, a, copy, jxl = _r6_tree(tmp_path)
    elsewhere = root / "B" / "x.jxl"
    assert com._drop_sent_originals(g, [a, copy], lambda s_: elsewhere) == [a, copy]
    third = root / "_EXPORT" / "OLD" / NAME
    third.parent.mkdir()
    shutil.copy2(a, third)
    assert com._drop_sent_originals(g, [a, copy, third], lambda s_: jxl) == [a, copy, third]
    (copy.parent / LEDGER).write_bytes((
        "# jxl-photo: originals this toolkit sent into this folder\r\n"
        "# name | size | md5 | how | source\r\n"
        f"{NAME} | 2000 | {_md5(copy)} | moved | ..\\TIFF16\\{NAME}\r\n").encode("utf-8"))
    assert com._drop_sent_originals(g, [a, copy], lambda s_: jxl) == [a, copy]
    (copy.parent / LEDGER).unlink()
    b = bytearray(copy.read_bytes())
    b[7] ^= 1
    copy.write_bytes(bytes(b))
    assert com._drop_sent_originals(g, [a, copy], lambda s_: jxl, read=False) == [a]
    assert com._drop_sent_originals(g, [a, copy], lambda s_: jxl) == [a, copy]


@needs_tools
@pytest.mark.parametrize("job", ["m6", "m6-otherdir"])
def test_r6_is_the_one_change_for_a_run_that_sends_nothing(tmp_path, job):
    """The exception, stated: a run without the option, a TIFF put by hand
    beside its JXL with its photo's bytes and no record. In the layout of
    that JXL folder (mode 6 into 16B_JXL) it is left out (v2.31.2-dev2:
    "Duplicate output destination", exit 2, at every run); in another layout
    it still stops as dev2 does."""
    root = tmp_path / HOSTILE
    src = root / "_EXPORT" / "TIFF16"
    _tiff(src / NAME, 1, True)
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6")
    assert rc == 0, text[-3000:]
    jf = root / "_EXPORT" / "16B_JXL"
    shutil.copy2(src / NAME, jf / NAME)             # by hand, no record
    assert not (jf / LEDGER).exists()
    keep = lambda: {k: v for k, v in _files(tmp_path / HOSTILE).items() if not _skip(k)}
    before = keep()
    args = _jobs(root, tmp_path)[job]
    rc, text = _run(tmp_path, "jxl_tiff_encoder.py", *args)
    if job == "m6":
        assert rc == 0 and "Left out: " + str(jf / NAME) in text, text[-3000:]
        assert keep() == before
    else:
        assert rc == 2 and "Duplicate output destination" in text, text[-3000:]
