"""Round M1 (2.31.2-dev6): "move the original" (--move-originals).

The plan of 2026-12-19 (AI_tools 261219_move_original_plan_v2), the owner's
answers: in a run that deletes (--delete-source) and sends originals
(--on-imperfect complete|all, or a per-class send), once the original is in
its JXL's folder, compared and recorded (round 127's copy, unchanged), the
encoder deletes its source -- copy, check, delete. No rename, no write to the
JXL nor to the ledger, no new verdict, no change to a finder: every stop lands
in a state of round 127R's table (1: the source and its copy; 5 or 6: the
copy alone).

This file is the plan's table 3.1 (V1-V25) and 3.2 (K0-K6) as a test: the
cells that release, parametrized by mode (2 with the output folder inside and
outside the tree, 5, 6, 7, 7 with its subfolder) and class (B: layers; A: DNG
private data, with `all`; F: CMYK; E: cut short); a test per other row; the
plants on the delete path; real kills (taskkill /F /T) at K1-K6, then three
runs; the equivalence with "complete, then the source deleted by hand" and
round 127R's states 5 and 6 on the state the option made; the owner's chain.
In every cell the source is gone only when its copy holds the MD5 the source
had. Hostile names, REAL cjxl/djxl/exiftool (skipped without them). The cells
fail on b244a77 (JXLPHOTO_SCRIPTS_UNDER_TEST=<a git archive of it>): the
option does not exist there.
"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
import tifffile

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = Path(os.environ.get("JXLPHOTO_SCRIPTS_UNDER_TEST") or REPO)
HOSTILE = "190815_Film_伊豆沼_夏 [FINAL] 50%"
NAME = "a [1] 50%off.tif"
PERFECT = "p [1].tif"
LEDGER = "jxlphoto_sent_originals.txt"
_TOOLS = ("cjxl", "djxl", "exiftool")
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in _TOOLS),
                                 reason=f"needs {', '.join(_TOOLS)} on PATH")
windows = pytest.mark.skipif(os.name != "nt", reason="Windows file system behaviour")
DEL = ["--delete-source", "--delete-confirm-off"]
MOVE = ["--move-originals"]
CMP = ["--on-imperfect", "complete"]
_LAYERS = [(37724, 7, 16, b"\x00" * 16, True)]        # Photoshop layers: class B
_DNG = [(50740, 1, 16, b"\x01" * 16, True)]           # DNG private data: class A
_MODS = {}


def _load(name):
    if name not in _MODS:
        sys.path.insert(0, str(SCRIPTS))
        try:
            spec = importlib.util.spec_from_file_location(f"m1_{name}",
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


def _run(tmp, script, *args, timeout=900, env=None):
    r = subprocess.run([sys.executable, str(SCRIPTS / script)] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=env or _env(tmp), stdin=subprocess.DEVNULL)
    out = r.stdout + r.stderr
    assert "Traceback (most recent call last)" not in out, out[-4000:]
    return r.returncode, out


def _md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def _summary(out):
    for line in out.split("\n"):
        line = line.rstrip("\r")
        if line.startswith("##JXLSUM## "):
            return json.loads(line[len("##JXLSUM## "):])
    raise AssertionError(f"no ##JXLSUM## line:\n{out[-3000:]}")


def _tiff(path, seed=1, extra=(), pages=1):
    """A small photo-like 16-bit TIFF (a gradient plus grain); every seed of
    one kind gives the same size, and is the same photo with other grain: a
    new export (round 130, #1130: a deleting run looks whether it is)."""
    rng = np.random.default_rng(seed)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:48, 0:64]
    tags = list(extra) + [(274, 3, 1, 1, True)]
    with tifffile.TiffWriter(path) as w:
        for i in range(pages):
            base = np.stack([x * 900 + 2000, y * 1200 + 3000, (x + y) * 500 + 1000], -1)
            base = base * 0.8 + 5000 * (1 + np.sin(x / 3) * np.cos(y / 4))[..., None]
            img = np.clip(base + rng.normal(0, 300, base.shape) + i * 400, 0,
                          65535).astype(np.uint16)
            w.write(img, photometric="rgb", extratags=tags, metadata=None)
    return path


def _layered(path, seed=1, pages=1):
    return _tiff(path, seed, _LAYERS, pages)


def _cmyk(path, seed=1):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    y, x = np.mgrid[0:32, 0:48]
    img = (np.stack([x * 3 + seed, y * 4, x + y, x * 0 + 10], -1) % 256).astype(np.uint8)
    tifffile.imwrite(path, img, photometric="separated", metadata=None)
    return path


def _cut(path, seed=1):
    """A TIFF cut short: its strip runs past the end of the file (class E)."""
    path = _tiff(path, seed)
    with tifffile.TiffFile(path) as t:
        off, n = t.pages[0].dataoffsets[0], t.pages[0].databytecounts[0]
    path.write_bytes(path.read_bytes()[:off + n // 2])
    return path


def _shift(path, secs):
    st = os.stat(path)
    os.utime(path, (st.st_atime + secs, st.st_mtime + secs))


def _files(base):
    return {str(p.relative_to(base)): _md5(p) for p in Path(base).rglob("*")
            if p.is_file() and not p.name.endswith(".lock")}


def _ledger_names(folder):
    p = Path(folder) / LEDGER
    if not p.is_file():
        return {}
    out = {}
    for ln in p.read_text(encoding="utf-8").split("\n"):
        parts = ln.rstrip("\r").split(" | ")
        if len(parts) == 7 and parts[3] == "copied":
            out[parts[0]] = parts
    return out


def _never_zero(src_md5, s, d):
    """The source is gone only when its copy holds the MD5 the source had."""
    if not Path(s).exists():
        assert Path(d).is_file(), f"{s} gone and no copy at {d}"
        assert _md5(d) == src_md5, f"{s} gone and {d} is not its bytes"
        assert Path(d).name in _ledger_names(Path(d).parent), "the copy has no line"


# ------------------------------------------------------------ the layouts
# (source folder, JXL folder, arguments) of each mode of the plan's table.
def _layout(base, mode):
    root = base / HOSTILE
    if mode in ("m6", "m7", "m7-sub"):
        src, jf = root / "_EXPORT" / "TIFF16", root / "_EXPORT" / "16B_JXL"
    else:
        src = root / "shoot" / "TIFF"
        jf = {"m2-in": root / "JXL2", "m2-out": base / "ALL_JXL [o]",
              "m5": root / "shoot" / "JXL_16bits"}[mode]
    args = {"m2-in": [root, jf, "--mode", "2"], "m2-out": [root, jf, "--mode", "2"],
            "m5": [root, "--mode", "5"], "m6": [root, "--mode", "6"],
            "m7": [root, "--mode", "7"],
            "m7-sub": [root, "--mode", "7", "--export-subfolder", "TIFF16"]}[mode]
    return root, src, jf, args


MODES = ["m2-in", "m2-out", "m5", "m6", "m7", "m7-sub"]
# class -> (maker, the choice that sends it, the exit code it gives).
CLASSES = {"B": (_layered, CMP, 0), "A": (lambda p: _tiff(p, 3, _DNG),
                                          ["--on-imperfect", "all"], 0),
           "F": (_cmyk, CMP, 1), "E": (_cut, CMP, 1)}
# The rows of the plan's 3.1 that this grid holds: V1 (A/B, written this run),
# V25 (A with `all`), V2 (C to F, no JXL), V3 (state 1 with --delete-skipped),
# V4 (state 1 without it: a copy whose JXL was up to date is not released).
ROWS = ["fresh", "state1-ds", "state1"]


def _row_label(row, cls):
    if row == "fresh":
        return {"A": "V25", "B": "V1"}.get(cls, "V2")
    return "V3" if row == "state1-ds" else "V4"


@needs_tools
@pytest.mark.parametrize("cls", list(CLASSES))
@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("row", ROWS)
def test_the_table_of_the_move(tmp_path, row, mode, cls):
    """Plan 3.1, the rows that release (V1, V2, V3, V25) and their neighbour
    V4, per mode and class: the exit code, what was deleted, the words, the
    summary key; the source gone only when its copy holds its MD5."""
    maker, choice, want_rc = CLASSES[cls]
    root, src, jf, args = _layout(tmp_path, mode)
    s, p, d = src / NAME, src / PERFECT, jf / NAME
    maker(s)
    _tiff(p, 2)
    for f in (s, p):
        _shift(f, -7200)
    s_md5 = _md5(s)
    if row != "fresh":
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *choice)
        assert rc == want_rc and d.is_file(), out[-3000:]
    jxl = jf / Path(NAME).with_suffix(".jxl")
    jxl_md5 = _md5(jxl) if jxl.is_file() else None
    extra = ["--delete-skipped"] if row == "state1-ds" else []
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *choice, "--sync", *extra, *DEL,
                   *MOVE, "--summary-json")
    label = _row_label(row, cls)
    released = not (label == "V4" and cls in ("A", "B"))
    assert rc == want_rc, (label, out[-4000:])
    _never_zero(s_md5, s, d)
    assert s.exists() != released, (label, out[-4000:])
    assert d.is_file() and _md5(d) == s_md5, out[-3000:]
    summ = _summary(out)
    assert summ.get("originals_moved") == (1 if released else 0), out[-3000:]
    if released:
        assert "ORIGINAL MOVED | " + NAME in out, out[-3000:]
        assert "ORIGINAL COPIED, SOURCE KEPT" not in out, out[-3000:]
        assert "1 moved (their source deleted)" in out, out[-3000:]
        by = {Path(e["file"]).name: e for e in summ["not_perfect"]}
        assert "original moved to" in by[NAME]["action"], by[NAME]
        assert not by[NAME]["action"].startswith("source kept"), by[NAME]
    else:
        assert "ORIGINAL COPIED, SOURCE KEPT | " + NAME in out, out[-3000:]
        assert "--delete-skipped lets --move-originals move it" in out, out[-3000:]
    # The perfect photo: deleted by the gate as without the option (V4: its
    # JXL was up to date, this run does not delete it).
    assert p.exists() == (label == "V4"), out[-3000:]
    if cls in ("A", "B"):
        assert jxl.is_file(), out[-3000:]
        if jxl_md5 is not None:
            assert _md5(jxl) == jxl_md5          # the move never writes the JXL
    else:
        assert not jxl.exists()
    # Run again: nothing changes, exit code of the photo's own (state 5/6).
    before = {k: v for k, v in _files(tmp_path).items() if "logs" not in k
              and "appdata" not in k and not k.endswith("jxlphoto_not_perfect.txt")}
    rc2, out2 = _run(tmp_path, "jxl_tiff_encoder.py", *args, *choice, "--sync", *extra,
                     *DEL, *MOVE)
    after = {k: v for k, v in _files(tmp_path).items() if "logs" not in k
             and "appdata" not in k and not k.endswith("jxlphoto_not_perfect.txt")}
    _never_zero(s_md5, s, d)
    assert "REFUSING" not in out2 and "Duplicate output destination" not in out2, out2[-3000:]
    if released:
        # Once the source is gone the copy is left out where it is searched
        # (R2), or is the photo of the run where nothing is at its output
        # (classes C to F in the layout that sent: their own error again).
        searched = mode in ("m2-in", "m5", "m6", "m7")     # the JXL folder in the tree
        assert rc2 == (want_rc if (cls in ("F", "E") and searched) else 0), out2[-3000:]
        if cls in ("A", "B"):
            assert after == before, (set(after) ^ set(before), out2[-3000:])


# ------------------------------------------------------- one row at a time
def _m6(tmp_path, name=NAME, maker=_layered):
    root, src, jf, args = _layout(tmp_path, "m6")
    s = maker(src / name)
    _tiff(src / PERFECT, 2)
    for f in src.iterdir():
        _shift(f, -7200)
    return root, src, jf, args, s, jf / name


def _copy_run(tmp_path, args, choice=CMP, rc=0):
    r, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *choice)
    assert r == rc, out[-3000:]
    return out


def _move_run(tmp_path, args, *extra, choice=CMP):
    return _run(tmp_path, "jxl_tiff_encoder.py", *args, *choice, "--sync", *extra, *DEL, *MOVE,
                "--summary-json")


@needs_tools
def test_v6_another_file_at_the_copy_s_name_is_never_released(tmp_path):
    """V6: a file of other bytes at the name (put by hand, or an older
    version: the photo saved again since the copy) -- "not sent", the source
    stays, the file is never touched."""
    root, src, jf, args, s, d = _m6(tmp_path)
    _copy_run(tmp_path, args)
    other = jf / "x.tif"
    _layered(other, 9)
    os.replace(other, d)                         # another photo at the copy's name
    d_md5, s_md5 = _md5(d), _md5(s)
    rc, out = _move_run(tmp_path, args, "--delete-skipped")
    assert rc == 0 and s.is_file() and _md5(s) == s_md5 and _md5(d) == d_md5, out[-3000:]
    assert "ORIGINAL NOT SENT | " + NAME in out and "ORIGINAL MOVED" not in out, out[-3000:]
    # An older version at the name: the photo saved again (other bytes).
    root, src, jf, args, s, d = _m6(tmp_path / "older")
    _copy_run(tmp_path / "older", args)
    _layered(s, 7)
    _shift(s, 3600)
    d_md5, s_md5 = _md5(d), _md5(s)
    rc, out = _move_run(tmp_path / "older", args, "--delete-skipped")
    assert rc == 0 and _md5(s) == s_md5 and _md5(d) == d_md5, out[-3000:]
    assert "older original is already there" in out and "ORIGINAL MOVED" not in out, out[-3000:]


@needs_tools
def test_v7_the_same_bytes_put_by_hand_are_recorded_then_released(tmp_path):
    """V7: the photo's bytes at the copy's name, put by hand, no line: the
    line is written (round 127, unchanged), then the source is released."""
    root, src, jf, args, s, d = _m6(tmp_path)
    jf.mkdir(parents=True)
    shutil.copy2(s, d)
    s_md5 = _md5(s)
    rc, out = _move_run(tmp_path, args)
    assert rc == 0, out[-3000:]
    _never_zero(s_md5, s, d)
    assert not s.exists() and NAME in _ledger_names(jf), out[-3000:]
    assert "ORIGINAL MOVED | " + NAME in out, out[-3000:]


@needs_tools
@pytest.mark.parametrize("how", ["sync-delete-skipped", "overwrite"])
def test_v8_a_same_size_version_saved_within_2_s_is_never_released(tmp_path, how):
    """V8 (the blind spot m4 of round 127R): the photo saved again with the
    same size, dated within 2 s of its copy. "Already there" by `stat` is
    wrong in its words; the source is never released: a --sync run skips its
    old JXL and the skipped JXL's proof fails (no mark); an --overwrite run
    writes its JXL again (a mark), and the release reads both whole, sees the
    difference and deletes nothing."""
    root, src, jf, args, s, d = _m6(tmp_path)
    _copy_run(tmp_path, args)
    _layered(s, 7)                                # same size, other bytes
    os.utime(s, (os.stat(d).st_atime, os.stat(d).st_mtime + 1))
    assert os.path.getsize(s) == os.path.getsize(d) and _md5(s) != _md5(d)
    s_md5, d_md5 = _md5(s), _md5(d)
    extra = ["--delete-skipped"] if how == "sync-delete-skipped" else ["--overwrite"]
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, *extra, *DEL, *MOVE)
    assert rc == 0 and _md5(s) == s_md5 and _md5(d) == d_md5, out[-3000:]
    assert "ORIGINAL COPIED, SOURCE KEPT | " + NAME in out, out[-3000:]
    assert ("not the photo byte for byte" if how == "overwrite" else
            "was not proven to be of this photo") in out, out[-3000:]


@needs_tools
def test_v10_a_skipped_jxl_of_another_version_is_never_released(tmp_path):
    """V10: a JXL of an earlier version, skipped by runs without --sync
    ("SKIP exists"), and the later version's original copied beside it by a
    `complete` run: with --delete-skipped the skipped JXL's proof fails, without
    it the run does not delete up-to-date sources -- the source stays either
    way (else the wrong JXL would stay for ever beside the moved original).
    A JXL made from another path: the overwrite guard refuses, nothing sent."""
    root, src, jf, args, s, d = _m6(tmp_path)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args)       # JXL of v0, nothing sent
    assert rc == 0 and not d.exists(), out[-3000:]
    jxl = jf / Path(NAME).with_suffix(".jxl")
    jxl_md5 = _md5(jxl)
    _layered(s, 7)                                    # v1, same size, dated before the JXL
    _shift(s, -3600)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP)  # SKIP (up to date), v1 sent
    assert _md5(jxl) == jxl_md5, out[-3000:]
    assert rc == 0 and d.is_file() and _md5(d) == _md5(s), out[-3000:]
    assert "SKIP" in out, out[-3000:]
    s_md5 = _md5(s)
    for extra in (["--delete-skipped"], []):
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, *extra, *DEL, *MOVE)
        assert s.is_file() and _md5(s) == s_md5, out[-3000:]
        assert "ORIGINAL MOVED" not in out, out[-3000:]
        assert "ORIGINAL COPIED, SOURCE KEPT | " + NAME in out, out[-3000:]
        assert _md5(jxl) == jxl_md5
    # A JXL made from another path at its name.
    root, src, jf, args, s, d = _m6(tmp_path / "w2")
    _copy_run(tmp_path / "w2", args)
    other_root, other_src, other_jf, other_args = _layout(tmp_path / "other", "m6")
    _layered(other_src / NAME, 5)
    _copy_run(tmp_path, other_args)
    jxl = jf / Path(NAME).with_suffix(".jxl")
    shutil.copy2(other_jf / jxl.name, jxl)
    s_md5 = _md5(s)
    for extra in (["--delete-skipped"], [], ["--sync", "--delete-skipped"]):
        rc, out = _run(tmp_path / "w2", "jxl_tiff_encoder.py", *args, *CMP, *extra, *DEL, *MOVE)
        assert s.is_file() and _md5(s) == s_md5, out[-3000:]
        assert "ORIGINAL MOVED" not in out, out[-3000:]


@needs_tools
@windows
def test_v11_read_only_files_are_never_released(tmp_path):
    """V11: a read-only source (its copy inherits the attribute, and the
    flush needs write access) or a read-only copy: kept, one sentence. A
    read-only ledger or JXL does not keep it (the release writes neither)."""
    import stat as _st
    root, src, jf, args, s, d = _m6(tmp_path)
    os.chmod(s, _st.S_IREAD)
    s_md5 = _md5(s)
    try:
        rc, out = _move_run(tmp_path, args)
        assert rc == 0 and s.is_file() and _md5(d) == s_md5, out[-3000:]
        assert "could not be flushed to the disk" in out, out[-3000:]
    finally:
        os.chmod(s, _st.S_IWRITE | _st.S_IREAD)
        if d.exists():
            os.chmod(d, _st.S_IWRITE | _st.S_IREAD)
    # The copy alone read-only (state 1).
    root, src, jf, args, s, d = _m6(tmp_path / "copy")
    _copy_run(tmp_path / "copy", args)
    os.chmod(d, _st.S_IREAD)
    try:
        rc, out = _move_run(tmp_path / "copy", args, "--delete-skipped")
        assert rc == 0 and s.is_file(), out[-3000:]
        assert "ORIGINAL COPIED, SOURCE KEPT" in out, out[-3000:]
    finally:
        os.chmod(d, _st.S_IWRITE | _st.S_IREAD)
    # The ledger and the JXL read-only: released.
    root, src, jf, args, s, d = _m6(tmp_path / "ledger")
    _copy_run(tmp_path / "ledger", args)
    jxl = jf / Path(NAME).with_suffix(".jxl")
    for f in (jf / LEDGER, jxl):
        os.chmod(f, _st.S_IREAD)
    s_md5 = _md5(s)
    try:
        rc, out = _move_run(tmp_path / "ledger", args, "--delete-skipped")
        assert rc == 0 and not s.exists(), out[-3000:]
        _never_zero(s_md5, s, d)
    finally:
        for f in (jf / LEDGER, jxl):
            os.chmod(f, _st.S_IWRITE | _st.S_IREAD)


@needs_tools
@windows
def test_v12_one_file_under_two_names_is_never_released(tmp_path):
    """V12: the copy's place is the source itself (mode 2 into a junction to
    the source's folder, into the same folder spelled in other case) or a
    hard link of it: in place or not sent, never released."""
    base = tmp_path
    src = base / HOSTILE / "TIFF"
    s = _layered(src / NAME)
    s_md5 = _md5(s)
    junction = base / "jn [j] 50%"
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(src)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    try:
        for out_dir in (junction, Path(str(src).upper())):
            rc, out = _run(tmp_path, "jxl_tiff_encoder.py", src, out_dir, "--mode", "2", *CMP,
                           *DEL, *MOVE)
            assert s.is_file() and _md5(s) == s_md5, out[-3000:]
            assert "ORIGINAL MOVED" not in out and "SOURCE KEPT" not in out, out[-3000:]
            for j in src.glob("*.jxl"):
                j.unlink()
    finally:
        os.rmdir(junction)
    # A hard link at the copy's name, recorded (state 1 made by hand).
    root, src2, jf, args, s2, d2 = _m6(tmp_path / "hl")
    _copy_run(tmp_path / "hl", args)
    d2.unlink()
    os.link(s2, d2)
    s2_md5 = _md5(s2)
    rc, out = _move_run(tmp_path / "hl", args, "--delete-skipped")
    assert s2.is_file() and _md5(s2) == s2_md5, out[-3000:]
    assert "ORIGINAL MOVED" not in out, out[-3000:]


@needs_tools
def test_v13_a_foreign_or_unreadable_record_or_lock_releases_nothing(tmp_path):
    """V13: a ledger of another program, a folder at the ledger's name or at
    its lock's: nothing sent, nothing released."""
    for case in ("foreign", "ledger-dir", "lock-dir"):
        root, src, jf, args, s, d = _m6(tmp_path / case)
        jf.mkdir(parents=True)
        if case == "foreign":
            (jf / LEDGER).write_text("my own notes\n", encoding="utf-8")
        elif case == "ledger-dir":
            (jf / LEDGER).mkdir()
        else:
            (jf / (LEDGER + ".lock")).mkdir()
        s_md5 = _md5(s)
        rc, out = _move_run(tmp_path / case, args)
        assert rc == 0 and s.is_file() and _md5(s) == s_md5, (case, out[-3000:])
        assert not d.exists() and "ORIGINAL MOVED" not in out, (case, out[-3000:])


@needs_tools
@windows
def test_v14_a_record_naming_the_photo_by_another_spelling_is_not_released(tmp_path):
    """V14: the ledger names the source by another spelling (a junction to
    its folder): not released, and it says why."""
    root, src, jf, args, s, d = _m6(tmp_path)
    _copy_run(tmp_path, args)
    junction = tmp_path / "other spelling [j]"
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(src)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    try:
        led = jf / LEDGER
        lines = led.read_text(encoding="utf-8").split("\n")
        new = []
        for ln in lines:
            parts = ln.rstrip("\r").split(" | ")
            if len(parts) == 7 and parts[0] == NAME:
                parts[4] = str(junction / NAME)
                ln = " | ".join(parts)
            new.append(ln.rstrip("\r"))
        led.write_text("\n".join(new), encoding="utf-8")
        s_md5 = _md5(s)
        rc, out = _move_run(tmp_path, args, "--delete-skipped")
        assert rc == 0 and s.is_file() and _md5(s) == s_md5, out[-3000:]
        assert "as sent from another path" in out, out[-3000:]
    finally:
        os.rmdir(junction)


@needs_tools
def test_v15_a_tiff_of_two_pages_moves_once(tmp_path):
    """V15: a layered TIFF of two pages (`m.jxl` and `m_page1.jxl`): one copy,
    released."""
    root, src, jf, args, s, d = _m6(tmp_path, name="m [2] 50%.tif",
                                    maker=lambda p: _layered(p, 4, pages=2))
    s_md5 = _md5(s)
    rc, out = _move_run(tmp_path, args)
    assert rc == 0 and not s.exists(), out[-3000:]
    _never_zero(s_md5, s, d)
    assert {f.name for f in jf.iterdir() if f.suffix == ".jxl" and f.name.startswith("m [2]")} \
        == {"m [2] 50%.jxl", "m [2] 50%_page1.jxl"}, sorted(p.name for p in jf.iterdir())
    assert out.count("ORIGINAL MOVED") == 1, out[-3000:]


@needs_tools
@pytest.mark.parametrize("mode", ["3", "4", "8", "0"])
def test_v17_modes_that_never_send_never_release(tmp_path, mode):
    """V17: modes 3 and 4 (a copy would be converted again), mode 8 and mode
    0 without an output folder (in place): nothing sent, nothing released.
    Round dev8 (N6 of the M2 check): refused up front there (exit 2, nothing
    written), as without a class sent -- its INFO lines promised a move."""
    src = tmp_path / HOSTILE / "Export_TIFF"
    s = _layered(src / NAME)
    s_md5 = _md5(s)
    target = src if mode == "0" else tmp_path / HOSTILE
    before = sorted(str(f) for f in (tmp_path / HOSTILE).rglob("*"))
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", target, "--mode", mode, *CMP, *DEL, *MOVE,
                   "--summary-json")
    assert rc == 2 and s.is_file() and _md5(s) == s_md5, out[-3000:]
    assert "--move-originals moves an original into its JXL's folder: in mode " + mode in out
    assert "ORIGINAL MOVED" not in out and "until its original is moved" not in out
    assert sorted(str(f) for f in (tmp_path / HOSTILE).rglob("*")) == before


@needs_tools
def test_v18_staging_releases_after_the_outputs_reached_their_folder(tmp_path):
    """V18: with --staging the original moves once the run's outputs left the
    staging folder."""
    root, src, jf, args, s, d = _m6(tmp_path)
    stg = tmp_path / "staging [s]"
    stg.mkdir()
    s_md5 = _md5(s)
    rc, out = _move_run(tmp_path, args, "--staging", stg)
    assert rc == 0 and not s.exists(), out[-3000:]
    _never_zero(s_md5, s, d)
    assert (jf / Path(NAME).with_suffix(".jxl")).is_file()


@needs_tools
def test_v19_a_dry_run_writes_nothing(tmp_path):
    """V19: --dry-run says "would move" (a first run) or "would be deleted
    once checked" (state 1) and writes nothing."""
    root, src, jf, args, s, d = _m6(tmp_path)
    before = _files(root)
    rc, out = _move_run(tmp_path, args, "--dry-run")
    assert rc == 0 and _files(root) == before, out[-3000:]
    assert "would move the original to" in out, out[-3000:]
    _copy_run(tmp_path, args)
    before = _files(root)
    rc, out = _move_run(tmp_path, args, "--dry-run", "--delete-skipped")
    assert rc == 0 and _files(root) == before, out[-3000:]
    assert "its source would be deleted once checked" in out, out[-3000:]


@needs_tools
def test_v22_each_refusal_exits_2_before_anything(tmp_path):
    """V22: --move-originals without --delete-source, without a class sent,
    with --restamp-moved, with the overwrite guard off: exit 2, nothing
    written, the option named (the guard's own refusal comes first)."""
    root, src, jf, args, s, d = _m6(tmp_path)
    before = _files(tmp_path / "w") if (tmp_path / "w").exists() else None
    before = _files(root)
    cases = [
        ([*CMP, *MOVE], "--move-originals"),
        ([*CMP, "--delete-skipped", *MOVE], "--move-originals"),
        ([*DEL, *MOVE], "--move-originals"),
        ([*DEL, *MOVE, "--on-imperfect", "list"], "--move-originals"),
        ([*DEL, *MOVE, *CMP, "--on-content-out", "list", "--on-failed", "list"],
         "--move-originals"),
        ([*DEL, *MOVE, *CMP, "--restamp-moved"], "--move-originals"),
        ([*DEL, *MOVE, *CMP, "--no-overwrite-guard"], "guard"),
    ]
    for extra, word in cases:
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *extra)
        assert rc == 2 and word in out, (extra, rc, out[-2000:])
        assert _files(root) == before, extra
    # A per-class send is a class sent: accepted.
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *DEL, *MOVE, "--on-content-out",
                   "send", "--dry-run")
    assert rc == 0, out[-2000:]


def test_v22_the_wizard_refuses_it_in_the_expert_flags():
    """V22 / the plan's 4.1: typed in the wizard's expert flags, refused with
    one sentence before any HHMM token (round M2 asks it properly)."""
    wiz = _load("jxl_photo")
    for flags in ("--move-originals", "--delete-source --on-imperfect complete "
                  "--move-originals", "--on-imperfect all --move-originals"):
        why = wiz._expert_flags_problem("tiff", "jxl", flags)
        assert why and "--move-originals" in why and "wizard" in why, (flags, why)
    assert wiz._expert_flags_problem("tiff", "jxl", "--on-imperfect complete") is None


def test_v23_a_serve_process_refuses_it_by_name():
    """V23: a serve process refuses --move-originals, named first even with
    --delete-source."""
    enc = _load("jxl_tiff_encoder")
    for opts in (["--move-originals"], ["--delete-source", "--move-originals"],
                 ["--on-imperfect", "complete", "--move-originals"]):
        why = enc._common._serve_refusal(enc._G, opts)
        assert why and "--move-originals" in why, (opts, why)


def test_v24_the_transcoder_has_no_such_option(tmp_path):
    """V24: the transcoder keeps copying: the option is not one of its own."""
    rc, out = _run(tmp_path, "jxl_jpeg_transcoder.py", tmp_path, "--move-originals")
    assert rc == 2 and "--move-originals" in out, out[-2000:]


# ----------------------------------------------- the release, step by step
class _G:
    """A script stand-in for the release's in-process tests."""


def _release_env(tmp_path, monkeypatch, sent=True, mark=True):
    enc = _load("jxl_tiff_encoder")
    com, g = enc._common, enc._G
    enc._SEND_STATE.clear()
    enc._SEND_STATE.update(classes=com._send_classes("complete"), sources={},
                           counts={k: 0 for k in com._SEND_STATUSES}, choice="complete",
                           move=True)
    monkeypatch.setattr(enc, "_ctrl_c_seen", False, raising=False)
    monkeypatch.setattr(enc, "_abort_reason", None, raising=False)
    src = tmp_path / HOSTILE / "_EXPORT" / "TIFF16"
    jf = tmp_path / HOSTILE / "_EXPORT" / "16B_JXL"
    s = src / NAME
    s.parent.mkdir(parents=True)
    s.write_bytes(b"photo" * 3000)
    out = jf / Path(NAME).with_suffix(".jxl")
    jf.mkdir(parents=True)
    out.write_bytes(b"JXL")
    d = jf / NAME
    if sent:
        st, why = com._send_original(g, s, d)
        assert st == "copied", why
    m = (os.stat(s).st_size, os.stat(s).st_mtime_ns) if mark else None
    return enc, com, g, s, d, out, m


def test_each_step_of_the_release_keeps_the_source(tmp_path, monkeypatch):
    """The plan's 4.2, each step on its own: a stop, a class never sent, no
    mark (with its reason), no main JXL (V16), one file, no line, a line of
    another photo, a flush that fails -- the source stays, the reason said;
    with everything in order it goes."""
    enc, com, g, s, d, out, m = _release_env(tmp_path, monkeypatch)
    B = {com.NP_PICTURE}
    monkeypatch.setattr(enc, "_ctrl_c_seen", True, raising=False)
    assert "stopped" in com._release_source(g, s, d, B, m, out)
    monkeypatch.setattr(enc, "_ctrl_c_seen", False, raising=False)
    monkeypatch.setattr(enc, "_abort_reason", "disk full", raising=False)
    assert "stopped" in com._release_source(g, s, d, B, m, out)
    monkeypatch.setattr(enc, "_abort_reason", None, raising=False)
    for c in (com.NP_ENVIRONMENT, com.NP_SAFETY, com.NP_POLICY, com.NP_UNVERIFIED):
        assert com._release_source(g, s, d, B | {c}, m, out), c          # V5
    enc._SEND_STATE["unproven"] = {com._np_key(s): "why it was not proven"}
    why = com._release_source(g, s, d, B, None, out)
    assert "not proven" in why and "why it was not proven" in why
    # A photo with no class A or B and a JXL at its output: a mark too.
    assert "not proven" in com._release_source(g, s, d, {com.NP_UNEXPECTED}, None, out)
    # Round M2 (m2 of the M1 check): a pixel check that failed keeps it.
    assert "pixel check" in com._release_source(g, s, d, {com.NP_PIXELS}, m, out)
    gone = out.with_name("gone.jxl")
    assert "not at its place" in com._release_source(g, s, d, B, m, gone)       # V16
    assert com._release_source(g, s, d, B, m, None)
    monkeypatch.setattr(com, "_same_file", lambda a, b: None)
    assert "cannot be told" in com._release_source(g, s, d, B, m, out)
    monkeypatch.setattr(com, "_same_file", lambda a, b: True)
    assert "source itself" in com._release_source(g, s, d, B, m, out)
    monkeypatch.undo()
    enc, com, g, s2, d2, out2, m2 = _release_env(tmp_path / "2", monkeypatch)
    led = (d2.parent / LEDGER).read_text(encoding="utf-8")
    (d2.parent / LEDGER).write_text(led.replace(NAME, "other.tif"), encoding="utf-8")
    assert "does not record" in com._release_source(g, s2, d2, B, m2, out2)
    (d2.parent / LEDGER).write_text(led, encoding="utf-8")
    monkeypatch.setattr(com, "_flush_to_disk", lambda gg, p: False)
    assert "flushed" in com._release_source(g, s2, d2, B, m2, out2)
    monkeypatch.undo()
    enc, com, g, s3, d3, out3, m3 = _release_env(tmp_path / "3", monkeypatch)
    _shift(s3, 5)
    assert "changed since this run's delete checks" in com._release_source(g, s3, d3, B, m3,
                                                                           out3)
    assert s3.is_file()
    enc, com, g, s4, d4, out4, m4 = _release_env(tmp_path / "4", monkeypatch)
    s4_md5 = _md5(s4)
    assert com._release_source(g, s4, d4, B, m4, out4) is None
    _never_zero(s4_md5, s4, d4)
    assert not s4.exists()
    # Classes C to F with nothing at their outputs need no mark (V2).
    enc, com, g, s5, d5, out5, m5 = _release_env(tmp_path / "5", monkeypatch, mark=False)
    out5.unlink()
    assert com._release_source(g, s5, d5, {com.NP_UNSUPPORTED}, None, out5) is None
    assert not s5.exists() and d5.is_file()


def test_the_release_mark_conditions(tmp_path, monkeypatch):
    """The plan's 4.2, step 4: the encoder's gate marks a TIFF only when every
    page is settled, every final JXL is one this run planned and at its place
    (with staging: it reached its folder), every skipped page is proven, the
    TIFF did not change -- and (the coder's fail-closed additions) each JXL
    passes the gate's structural check and carries its jxlphoto-origin."""
    import struct
    enc = _load("jxl_tiff_encoder")
    monkeypatch.setattr(enc, "DELETE_SKIPPED", True)
    tif = tmp_path / HOSTILE / NAME
    tif.parent.mkdir(parents=True)
    tif.write_bytes(b"II*\x00" + b"\x00" * 100)
    good = tif.with_suffix(".jxl")
    good.write_bytes(b"\x00\x00\x00\x0cJXL \r\n\x87\n" + struct.pack(">I", 12) + b"jxlc"
                     + b"\xff\x0a\x00\x00")
    tk, final = str(tif), str(good)
    r_ok = ((tk, 0), "ok", final, 1.0)
    r_skip = ((tk, 0), "skipped", final, None)
    by_final = {final: good}
    proof = {(os.path.normcase(tk), os.path.normcase(final)): True}
    P = enc._release_mark_problem
    assert P(tk, [r_ok], by_final, False, set(), {}) is None
    assert P(tk, [r_skip], by_final, False, set(), proof) is None
    assert "was not proven" in P(tk, [r_skip], by_final, False, set(), {})
    assert P(tk, [((tk, 0), "error", final, None)], by_final, False, set(), {})
    assert "not one this run planned" in P(tk, [r_ok], {}, False, set(), {})
    assert "staging" in P(tk, [r_ok], by_final, True, set(), {})
    assert P(tk, [r_ok], by_final, True, {os.path.normcase(final)}, {}) is None
    good.write_bytes(good.read_bytes()[:-2])            # cut short
    assert "integrity" in P(tk, [r_ok], by_final, False, set(), {})
    good.unlink()
    assert "not at its place" in P(tk, [r_ok], by_final, False, set(), {})
    good.write_bytes(b"\x00\x00\x00\x0cJXL \r\n\x87\n" + struct.pack(">I", 12) + b"jxlc"
                     + b"\xff\x0a\x00\x00")
    monkeypatch.setattr(enc, "_origin_unread_of", lambda k: True)
    assert "jxlphoto-origin" in P(tk, [r_ok], by_final, False, set(), {})
    monkeypatch.setattr(enc, "_origin_unread_of", lambda k: False)
    monkeypatch.setattr(enc, "_source_changed_since_read", lambda p: True)
    assert "changed" in P(tk, [r_ok], by_final, False, set(), {})
    # Without --move-originals nothing is marked; with it, the size and date.
    monkeypatch.setattr(enc, "_source_changed_since_read", lambda p: False)
    enc._SEND_STATE.clear()
    enc._release_mark(tk, [r_ok], by_final, False, set(), {})
    assert "release" not in enc._SEND_STATE
    enc._SEND_STATE["move"] = True
    # Round M2 (m2 of the M1 check): and its pixels -- a check that fails
    # gives no mark (this stand-in TIFF and JXL cannot be compared).
    enc._release_mark(tk, [r_ok], by_final, False, set(), {})
    assert "release" not in enc._SEND_STATE
    assert "pixel check" in enc._SEND_STATE["unproven"][enc._common._np_key(tk)]
    monkeypatch.setattr(enc, "_release_pixel_problem", lambda *a, **k: None)
    enc._release_mark(tk, [r_ok], by_final, False, set(), {})
    st = os.stat(tif)
    assert enc._SEND_STATE["release"] == {enc._common._np_key(tk): (st.st_size,
                                                                     st.st_mtime_ns)}
    enc._SEND_STATE.clear()


def test_the_release_reads_both_files_whole_under_the_lock(tmp_path, monkeypatch):
    """Rule of the brief: never on `stat` alone -- the source and the copy are
    read whole at that moment, under the ledger's lock, and compared with
    the ledger line: a copy of other bytes with the right size and date, a
    line with another MD5, a file changed during the read keep the source."""
    enc, com, g, s, d, out, m = _release_env(tmp_path, monkeypatch)
    B = {com.NP_PICTURE}
    held = []
    real_md5, real_locked = com.md5_of_file, com._ledger_locked

    def md5(p):
        held.append((Path(p).name, os.path.exists(str(d.parent / (LEDGER + ".lock")))))
        return real_md5(p)
    monkeypatch.setattr(com, "md5_of_file", md5)
    st = os.stat(d)
    b = bytearray(d.read_bytes())
    b[100] ^= 0x55
    os.chmod(d, 0o600)
    d.write_bytes(bytes(b))                        # same size, same date
    os.utime(d, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert "byte for byte" in com._release_source(g, s, d, B, m, out)
    assert {n for n, _l in held} == {NAME} and len(held) == 2 and all(lk for _n, lk in held)
    assert s.is_file()
    # The ledger line's MD5 swapped (the copy and the source the same).
    enc, com, g, s, d, out, m = _release_env(tmp_path / "2", monkeypatch)
    monkeypatch.setattr(com, "md5_of_file", real_md5)
    led = d.parent / LEDGER
    parts = [ln.split(" | ") for ln in led.read_text(encoding="utf-8").split("\n")]
    for p in parts:
        if len(p) == 7:
            p[2] = "0" * 32
    led.write_text("\n".join(" | ".join(p) for p in parts), encoding="utf-8")
    assert "not as recorded" in com._release_source(g, s, d, B, m, out)
    assert s.is_file()
    # The source swapped during its read.
    enc, com, g, s, d, out, m = _release_env(tmp_path / "3", monkeypatch)

    def swap(p):
        r = real_md5(p)
        if Path(p) == s:
            time.sleep(0.05)
            raw = bytearray(s.read_bytes())
            raw[200] ^= 1
            s.write_bytes(bytes(raw))
        return r
    monkeypatch.setattr(com, "md5_of_file", swap)
    # Round M2 (m1 of the M1 check): the source is held while it is compared
    # (on Windows the write is refused; elsewhere the date changed).
    why = com._release_source(g, s, d, B, m, out)
    assert why and ("changed while they were compared" in why or "cannot be read" in why), why
    assert s.is_file()
    # The copy swapped during its read.
    enc, com, g, s, d, out, m = _release_env(tmp_path / "4", monkeypatch)

    def swap_d(p):
        r = real_md5(p)
        if Path(p) == d:
            time.sleep(0.05)
            raw = bytearray(d.read_bytes())
            raw[200] ^= 1
            d.write_bytes(bytes(raw))
        return r
    monkeypatch.setattr(com, "md5_of_file", swap_d)
    why = com._release_source(g, s, d, B, m, out)
    assert why and ("changed while they were compared" in why or "cannot be read" in why), why
    assert s.is_file()
    assert real_locked is com._ledger_locked


_HOLD = r'''
import importlib.util, sys, time
from pathlib import Path
scripts, folder, flag = sys.argv[1:]
spec = importlib.util.spec_from_file_location("jxl_photo_common", scripts + "/jxl_photo_common.py")
com = importlib.util.module_from_spec(spec)
sys.modules["jxl_photo_common"] = com
spec.loader.exec_module(com)
with com._ledger_locked(folder):
    Path(flag).write_text("held", encoding="utf-8")
    time.sleep(60)
'''


def _hold_lock(tmp_path, folder):
    holder = tmp_path / "hold.py"
    holder.write_text(_HOLD, encoding="utf-8")
    flag = tmp_path / "held.flag"
    p = subprocess.Popen([sys.executable, str(holder), str(SCRIPTS), str(folder), str(flag)],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    for _ in range(300):
        if flag.exists():
            return p
        time.sleep(0.05)
    p.kill()
    raise AssertionError("the lock holder did not start")


def test_v21_a_lock_held_by_another_run_keeps_the_source_and_the_copy(tmp_path,
                                                                    monkeypatch):
    """V21: the release and R4 both take the ledger's lock; held by another
    process past the wait, the source (release) and the copy (R4) stay."""
    enc, com, g, s, d, out, m = _release_env(tmp_path, monkeypatch)
    monkeypatch.setattr(com, "_SENT_LEDGER_LOCK_TIMEOUT_S", 1.0)
    p = _hold_lock(tmp_path, d.parent)
    try:
        why = com._release_source(g, s, d, {com.NP_PICTURE}, m, out)
        assert why and "lock" in why and s.is_file(), why
    finally:
        p.kill()
        p.wait()
    assert com._release_source(g, s, d, {com.NP_PICTURE}, m, out) is None
    assert not s.exists() and d.is_file()


def test_r4_removes_a_copy_only_under_the_lock(tmp_path, monkeypatch):
    """The plan's 4.2 ("R4 sob a trava", its own commit): R4 removes a copy
    whose photo now has a perfect JXL only under the ledger's lock -- held by
    another process past the wait, the copy stays; free, it goes (the source
    there with the same bytes, as before)."""
    enc, com, g, s, d, out, m = _release_env(tmp_path, monkeypatch)
    monkeypatch.setattr(com, "_SENT_LEDGER_LOCK_TIMEOUT_S", 1.0)
    enc._NOT_PERFECT.clear()
    enc._NOT_PERFECT_HANDLED.clear()
    enc._NOT_PERFECT_HANDLED[com._np_key(s)] = str(out)
    p = _hold_lock(tmp_path, d.parent)
    try:
        assert com._drop_redundant_copies(g, None) == 0
        assert d.is_file() and s.is_file()
    finally:
        p.kill()
        p.wait()
    try:
        assert com._drop_redundant_copies(g, None) == 1
        assert not d.exists() and s.is_file()
        assert NAME not in _ledger_names(d.parent)
    finally:
        enc._NOT_PERFECT_HANDLED.clear()


# ------------------------------------------- plants and kills, in a subprocess
_PLANT = r'''
import importlib.util, os, runpy, sys, time
from pathlib import Path
scripts, plant, flag, script, *argv = sys.argv[1:]
spec = importlib.util.spec_from_file_location("jxl_photo_common", scripts + "/jxl_photo_common.py")
com = importlib.util.module_from_spec(spec)
sys.modules["jxl_photo_common"] = com
spec.loader.exec_module(com)
state = {"release": False}

def block(where):
    Path(flag).write_text(where, encoding="utf-8")
    while True:
        time.sleep(1)

real_locked = com._release_locked
def locked(g, source, dest, mark):
    state["release"] = True
    state["src"], state["dst"] = str(source), str(dest)
    try:
        return real_locked(g, source, dest, mark)
    finally:
        state["release"] = False
com._release_locked = locked

def flip(p):
    raw = bytearray(Path(p).read_bytes())
    raw[300] ^= 1
    Path(p).write_bytes(bytes(raw))

if plant == "K1":
    def copy(source, tmp):
        with open(source, "rb") as f, open(tmp, "wb") as o:
            o.write(f.read()[:1000]); o.flush()
        block("K1")
    com._copy_flushed = copy
elif plant == "K2":
    real_change = com._ledger_change
    def change(folder, name, entry=None, drop=False):
        if entry is not None and not drop:
            block("K2")
        return real_change(folder, name, entry=entry, drop=drop)
    com._ledger_change = change
elif plant == "K3":
    real_rename = com._rename_into_place
    def rename(tmp, final, *a, **k):
        if str(final).lower().endswith((".tif", ".tiff")):
            block("K3")
        return real_rename(tmp, final, *a, **k)
    com._rename_into_place = rename
elif plant in ("K4", "K6", "changed_before_release", "ledger_swapped"):
    real_release = com._release_source
    def release(g, source, dest, cls, mark, output=None):
        if plant == "K4":
            block("K4")
        if plant == "changed_before_release":
            flip(source)
        if plant == "ledger_swapped":
            led = Path(dest).parent / com.SENT_LEDGER_FILE
            led.write_text(led.read_text(encoding="utf-8").replace(
                Path(dest).name + " | ", Path(dest).name + " | 1"), encoding="utf-8")
        r = real_release(g, source, dest, cls, mark, output)
        if plant == "K6" and r is None:
            block("K6")
        return r
    com._release_source = release
elif plant in ("K5", "swap_source", "swap_copy"):
    real_md5 = com.md5_of_file
    seen = []
    def md5(p):
        if state["release"]:
            seen.append(p)
            if plant == "K5":
                block("K5")
            r = real_md5(p)
            if plant == "swap_source" and str(p) == state["src"]:
                flip(p)
            if plant == "swap_copy" and str(p) == state["dst"]:
                flip(p)
            return r
        return real_md5(p)
    com.md5_of_file = md5
elif plant == "flush_fails":
    real_flush = com._flush_to_disk
    def flush(g, p):
        if str(p).lower().endswith((".tif", ".tiff")):
            return False
        return real_flush(g, p)
    com._flush_to_disk = flush
elif plant == "changed_before_gate":
    real_drop = com._drop_redundant_copies
    def drop(g, sources=None, dry_run=False, entries=None):
        if sources is not None:
            for s in sorted(sources, key=str):
                pass
            for p in Path(os.environ["M1_SRC"]).glob("a *.tif"):
                flip(p)
        return real_drop(g, sources, dry_run=dry_run, entries=entries)
    com._drop_redundant_copies = drop
sys.argv = [scripts + "/" + script, *argv]
runpy.run_path(sys.argv[0], run_name="__main__")
'''


def _planted(tmp_path, plant, args, kill=False, env=None):
    """Run the encoder with a plant; kill=True: wait for the plant's flag and
    end the process tree with taskkill /F /T (a real kill)."""
    wrapper = tmp_path / "plant.py"
    wrapper.write_text(_PLANT, encoding="utf-8")
    flag = tmp_path / f"{plant}.flag"
    flag.unlink(missing_ok=True)
    cmd = [sys.executable, str(wrapper), str(SCRIPTS), plant, str(flag),
           "jxl_tiff_encoder.py", *[str(a) for a in args]]
    if not kill:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=900, env=env or _env(tmp_path),
                           stdin=subprocess.DEVNULL)
        out = r.stdout + r.stderr
        assert "Traceback (most recent call last)" not in out, out[-4000:]
        return r.returncode, out
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL, env=env or _env(tmp_path))
    try:
        for _ in range(3000):
            if flag.exists() or p.poll() is not None:
                break
            time.sleep(0.05)
        assert flag.exists(), f"the plant {plant} was never reached (rc {p.poll()})"
    finally:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)],
                           capture_output=True)
        else:
            p.kill()
        p.wait(timeout=60)
    return None, None


@needs_tools
@pytest.mark.parametrize("plant, words", [
    # Round M2 (m1 of the M1 check): both are held while they are compared,
    # so another program's write during the compare is refused.
    ("swap_source", "cannot be read" if os.name == "nt" else "changed while they were compared"),
    ("swap_copy", "cannot be read" if os.name == "nt" else "changed while they were compared"),
    ("flush_fails", "could not be flushed"),
    ("ledger_swapped", "not as recorded"),
    ("changed_before_release", "the photo changed since this run read it"),
    ("changed_before_gate", "the photo changed since this run read it"),
])
def test_plants_on_the_delete_path_keep_the_source(tmp_path, plant, words):
    """The brief's plants: the source or the copy swapped between the read and
    the unlink, a flush that fails, the ledger line swapped, the source
    rewritten after the gate or before it: the source stays (or the file
    that is there now does), the copy is never removed, the reason said."""
    root, src, jf, args, s, d = _m6(tmp_path)
    rc, out = _planted(tmp_path, plant, [*args, *CMP, "--sync", *DEL, *MOVE],
                       env=_env(tmp_path, M1_SRC=str(src)))
    assert rc == 0, out[-3000:]
    assert s.is_file() and d.is_file(), out[-3000:]
    assert "ORIGINAL COPIED, SOURCE KEPT | " + NAME in out and words in out, out[-3000:]
    assert "ORIGINAL MOVED" not in out, out[-3000:]


# (where it died) -> the state the disk is in after the kill
_KILLS = {"K1": "0", "K2": "0", "K3": "0", "K4": "1", "K5": "1", "K6": "5"}


@needs_tools
@windows
@pytest.mark.parametrize("where", list(_KILLS))
def test_a_real_kill_at_each_step_lands_in_a_known_state(tmp_path, where):
    """Plan 3.2: taskkill /F /T at K1-K6 (K0 is a run never started), then
    three runs (plain --sync, the move, the move again): exit 0, never zero
    copies, and the end state is the move's (state 5)."""
    root, src, jf, args, s, d = _m6(tmp_path)
    s_md5 = _md5(s)
    _planted(tmp_path, where, [*args, *CMP, "--sync", *DEL, *MOVE], kill=True)
    _never_zero(s_md5, s, d)
    state = _KILLS[where]
    if state == "0":
        assert s.is_file() and not d.exists()
    elif state == "1":
        assert s.is_file() and d.is_file() and NAME in _ledger_names(jf)
    else:
        assert not s.exists() and d.is_file()
    for extra in ([], [*DEL, *MOVE, "--delete-skipped"], [*DEL, *MOVE, "--delete-skipped"]):
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *extra)
        assert rc == 0, out[-3000:]
        assert "REFUSING" not in out and "Duplicate output destination" not in out
        _never_zero(s_md5, s, d)
    assert not s.exists() and _md5(d) == s_md5
    assert (jf / Path(NAME).with_suffix(".jxl")).is_file()


# ---------------------------------------------------------- equivalence
def _tree_files(base):
    return {k: v for k, v in _files(base).items()
            if not k.startswith(("logs", "appdata")) and "jxlphoto_not_perfect" not in k}


@needs_tools
@pytest.mark.parametrize("mode", ["m6", "m7-sub", "m2-out"])
def test_the_move_equals_complete_then_the_source_deleted_by_hand(tmp_path, mode):
    """The plan's oracle: after a moving run the tree (names, the MD5 of every
    file but the JXLs -- whose record holds the time of the encode --, the
    ledger) is the tree of "the same run without --move-originals, then the
    imperfect sources deleted by hand", made at the same path."""
    trees = {}
    base = tmp_path / "w"
    for way in ("hand", "move"):
        if base.exists():
            shutil.rmtree(base)
        root, src, jf, args = _layout(base, mode)
        _layered(src / NAME, 1)
        _cmyk(src / "c [1].tif")
        _tiff(src / PERFECT, 2)
        for f in src.iterdir():
            os.utime(f, (1_700_000_000, 1_700_000_000))
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, *DEL,
                       *(MOVE if way == "move" else []))
        assert rc == 1, out[-3000:]                   # the CMYK's own error
        if way == "move":
            # The end block (no --summary-json) says where each original is:
            # round M2 (m4 of the M1 check) files each under its own meaning.
            assert out.count(", original moved (1): ") == 2, out[-3000:]
            assert out.count("its original was moved into its JXL's folder") == 2
            assert "picture content left out (1)" not in out
        if way == "hand":
            (src / NAME).unlink()
            (src / "c [1].tif").unlink()
        trees[way] = {k: (v if not k.lower().endswith(".jxl") else "jxl")
                      for k, v in _files(base).items()
                      if "jxlphoto_not_perfect" not in k}
    assert trees["move"] == trees["hand"], {k: (trees["move"].get(k), trees["hand"].get(k))
                                            for k in set(trees["move"]) | set(trees["hand"])
                                            if trees["move"].get(k) != trees["hand"].get(k)}
    assert any(k.endswith(LEDGER) for k in trees["move"])


def _r127r():
    import test_r127r_recorded_copy as r127r
    return r127r


_R127R_JOBS = ["m6", "m6-sync", "m6-ow", "m6-cmp", "m6-cmp-del", "m6-list-del", "m6-otherdir",
               "m6-otherdir-cmp-del", "m2-out", "m2-in", "m5", "m3", "m7", "m7-sub", "m8",
               "m8-del", "m6-dry"]


@needs_tools
@pytest.mark.parametrize("job", _R127R_JOBS)
@pytest.mark.parametrize("state", ["src_gone", "src_jxl_gone", "F_src_gone"])
def test_round_127r_states_5_and_6_hold_on_the_state_the_move_made(tmp_path, state, job):
    """Round 127R's table, its states 5 and 6 (and 5 with a CMYK), on the
    state --move-originals made, not by hand: every job of its table gives
    the exit code and the JXLs of its golden cell (less the perfect photo's,
    which the moving run deleted), leaves out what it left out, never stops
    on a duplicate or a refusal, never changes or removes the copy, deletes
    nothing but a file a later move releases with its copy in place."""
    r127r = _r127r()
    assert sorted(r127r.JOBS) == sorted(_R127R_JOBS)
    base = tmp_path / "w"
    root = base / HOSTILE
    src, jf = root / "_EXPORT" / "TIFF16", root / "_EXPORT" / "16B_JXL"
    _layered(src / NAME, 1)
    _tiff(src / PERFECT, 2)
    if state.startswith("F_"):
        _cmyk(src / "c.tif")
    for p in src.iterdir():
        _shift(p, -7200)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", root, "--mode", "6", *CMP, *DEL, *MOVE)
    assert rc == (1 if state.startswith("F_") else 0), out[-3000:]
    assert not (src / NAME).exists() and (jf / NAME).is_file(), out[-3000:]
    assert not (src / PERFECT).exists(), out[-3000:]
    if state == "src_jxl_gone":
        (jf / NAME).with_suffix(".jxl").unlink()
    copy_md5 = _md5(jf / NAME)
    before = r127r._files(base)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *r127r._jobs(root, base)[job])
    after = r127r._files(base)
    want_rc, want_jxl = r127r._golden(state, job)
    want_jxl = [j for j in want_jxl if PERFECT.replace(".tif", ".jxl") not in j]
    changed = {k for k in after if k in before and after[k] != before[k]}
    jxl = sorted(k for k in (set(after) - set(before)) | changed if k.lower().endswith(".jxl"))
    assert (rc, jxl) == (want_rc, want_jxl), (job, out[-4000:])
    assert "Duplicate output destination" not in out and "REFUSING" not in out, out[-3000:]
    assert (jf / NAME).is_file() and _md5(jf / NAME) == copy_md5, out[-3000:]
    gone = {k for k in set(before) - set(after) if not r127r._skip(k)}
    assert gone == set(), (gone, out[-3000:])
    left = sorted({r127r._short(base, m) for m in
                   __import__("re").findall(r"Left out: (.+?) -- ", out)})
    assert left == r127r._expected_left(state, job), (left, out[-3000:])


# ------------------------------------------------------------ hostile names
@needs_tools
def test_hostile_names_move(tmp_path):
    """`#7 [1] 50%.tif` (a ledger line starting with '#') in the hostile
    folder: moved; the next runs leave it out."""
    root, src, jf, args, s, d = _m6(tmp_path, name="#7 [1] 50%.tif")
    s_md5 = _md5(s)
    rc, out = _move_run(tmp_path, args)
    assert rc == 0 and not s.exists(), out[-3000:]
    _never_zero(s_md5, s, d)
    for extra in ([], [*DEL, *MOVE, "--delete-skipped"]):
        rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, "--sync", *extra)
        assert rc == 0 and _md5(d) == s_md5, out[-3000:]


# ---------------------------------------------------- without the option
@needs_tools
def test_without_the_option_nothing_moves_and_the_keys_are_those_of_before(tmp_path):
    """A run that sends and deletes without --move-originals copies, keeps
    the source, says COPIED, and its summary has no originals_moved."""
    root, src, jf, args, s, d = _m6(tmp_path)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *args, *CMP, *DEL, "--summary-json")
    assert rc == 0 and s.is_file() and d.is_file(), out[-3000:]
    summ = _summary(out)
    assert "originals_moved" not in summ and summ["originals_copied"] == 1
    assert "its source is never deleted" in out and "moved" not in out.lower().replace(
        "removed", ""), out[-3000:]


# ---------------------------------------------------------- the owner's chain
@needs_tools
def test_the_owners_chain_with_the_move(tmp_path):
    """The owner's layout (mode 7, TIFF16 -> 16B_JXL; then SRGB and MOBILE
    through --run-preset and manifests): MASTERS as a command line with
    complete + delete + move + the guard on (a preset that deletes is
    refused unattended, and the wizard refuses the option): TIFF16 holds
    only what could not leave (nothing here), sRGB and JXL_mobile hold the
    photos' JXLs, a second round changes nothing."""
    lib = tmp_path / "lib [1]"
    ev = lib / "2025" / HOSTILE
    tif = ev / "_EXPORT" / "TIFF16"
    _layered(tif / NAME, 1)
    _tiff(tif / PERFECT, 2)
    _cmyk(tif / "c [1].tif")
    home = tmp_path / "home [h]"
    home.mkdir()
    man = tmp_path / "manifests"
    man.mkdir()
    Y = str(lib / "2025")

    def csv(name, header, row):
        p = man / name
        p.write_text("﻿" + header + "\n" + row + "\n", encoding="utf-8")
        return str(p)

    common = {"last_input_dir": str(lib), "last_output_mode": "99", "last_workers": 2,
              "last_effort": 3, "last_use_ram": True}
    rec = {"last_origin_format": "jxl", "last_dest_format": "jxl",
           "last_conversion_type": "jxl_recompress", "last_overwrite_guard": False,
           "last_advanced_options": {"overwrite": False, "sync": True,
                                     "on_downgrade": "skip", "on_regeneration": "convert"}}
    presets = {
        "SRGB": {**common, **rec, "last_distance": 0.7, "last_manifest_path": csv(
            "m2.csv", "Source,Destination,Mode,Direction,OutputICC,Resize,Sharpen,RenameFrom,"
            "RenameTo,ExportSubfolder,ExportJxlFolder", f"{Y},,7,jxl2jxl,sRGB,,,,,16B_JXL,sRGB")},
        "MOBILE": {**common, **rec, "last_distance": 1.0, "last_manifest_path": csv(
            "m3.csv", "Source,Destination,Mode,Direction,OutputICC,Resize,Sharpen,RenameFrom,"
            "RenameTo,ExportSubfolder,ExportJxlFolder",
            f"{Y},,7,jxl2jxl,sRGB,long:32,screen,,,sRGB,JXL_mobile")},
    }
    (home / ".jxl_tools_config.json").write_text(
        json.dumps({"presets": presets, "dependencies_checked": False}, ensure_ascii=False),
        encoding="utf-8")
    env = _env(tmp_path, USERPROFILE=str(home), HOME=str(home))
    masters = [Y, "--mode", "7", "--export-subfolder", "TIFF16", "--export-jxl-folder",
               "16B_JXL", "--sync", "--distance", "0.05", "--workers", "2", *CMP, *DEL, *MOVE]

    def preset(name):
        r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_photo.py"), "--run-preset", name],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=900, env=env, stdin=subprocess.DEVNULL, cwd=str(tmp_path))
        out = r.stdout + r.stderr
        assert "Traceback (most recent call last)" not in out, out[-3000:]
        return r.returncode, out

    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *masters, env=env)
    assert rc == 1, out[-3000:]                       # the CMYK's own error
    assert sorted(p.name for p in tif.iterdir()) == [], out[-3000:]
    jf = ev / "_EXPORT" / "16B_JXL"
    assert {NAME, "c [1].tif"} <= {p.name for p in jf.iterdir()}, out[-3000:]
    for name in ("SRGB", "MOBILE"):
        rc, out = preset(name)
        assert rc == 0, (name, out[-3000:])
        assert NAME not in out and "c [1].tif" not in out, (name, out[-3000:])
    for folder in ("sRGB", "JXL_mobile"):
        names = sorted(p.name for p in (ev / "_EXPORT" / folder).rglob("*")
                       if p.is_file() and p.suffix.lower() in (".jxl", ".tif"))
        assert names == ["a [1] 50%off.jxl", "p [1].jxl"], (folder, names)
    before = _tree_files(lib)
    rc, out = _run(tmp_path, "jxl_tiff_encoder.py", *masters, env=env)
    assert rc == 0, out[-3000:]                       # nothing left in TIFF16
    for name in ("SRGB", "MOBILE"):
        rc, out = preset(name)
        assert rc == 0, (name, out[-3000:])
    assert _tree_files(lib) == before
