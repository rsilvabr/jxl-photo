#!/usr/bin/env python3
"""R8c of the 2026-11-30 audit fixes (2.31.1-dev13): A-058's "recovered
twin" is proven by its CONTENT, never by its name alone (the owner's call on
the R8b second review's S1).

Modes 6/7 with EXPORT_JPEG_FOLDER renamed in the overlay: a JPEG in that
folder whose JXL another source of the run also makes leaves the source list
only when it IS a copy of what that source is or was archived as — its MD5
is the checksums.md5 line of that JXL (_archive_of), or it has the bytes of
the other source. Anything else (another photo of the same name, no archive
yet, a checksums.md5 that cannot be read) stays a source, and the run aborts
on the duplicate output, exit 2, as v2.31.1-dev11 did (dev12 dropped it by
its name: exit 0, never archived).

  (1) a real recovered copy is left out, said as proven (`-k recovered`);
      a re-exported original: its recovery is proven by the archive line
      (`-k reexported`)
  (2) another photo of the same name stays a source: exit 2, nothing written
      or deleted, with and without --delete-source (`-k another_photo`)
  (3) the symmetric setup (EXPORT_JPEG_FOLDER = the user's JPEG folder),
      modes 6 and 7, three runs and a new JPEG, with --delete-source
      (`-k symmetric`; without it: test_auditfix_r8b_robustness.py
      `-k a058_symmetric`)
  (4) a checksums.md5 that cannot be read is no proof (`-k unreadable`)
  unit: the proof by bytes in the finder (`-k unit`)

Real codecs and ExifTool, in folders named with Japanese, [ ], a space and
"100%off %d". Pre-fix proof: the whole base commit (v2.31.1-dev12) extracted,
this file copied into its tests/ folder.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import jxl_jpeg_transcoder as tr  # noqa: E402

real = pytest.mark.skipif(
    any(shutil.which(t) is None for t in ("cjxl", "djxl", "exiftool")),
    reason="needs cjxl, djxl and exiftool")

HOSTILE = "250118_吾妻山公園_菜の花 [FINAL] 100%off %d"
BACK = "JPEG_back 写真"
DUP = "Duplicate output destination"
PROVEN = "recovered copies, proven by their content"
NOT_PROVEN = "are not proven copies of it"
# The new export itself, without a capture time: in no JXL, and named for it since
# 3.0.0-beta2 (until then "SKIP (exists)", exit 0).
NOT_ARCHIVED = "it is not what DSC_0001 (2).jxl was made from"


# ----------------------------------------------------------------- helpers
def _env(tmp_path, **extra):
    for sub in ("logs", "appdata"):
        (tmp_path / sub).mkdir(exist_ok=True)
    env = {**os.environ, "JXLPHOTO_SETTINGS": "", "JXLPHOTO_JXL_THUMB": "0",
           "JXLPHOTO_LOG_DIR": str(tmp_path / "logs"), "APPDATA": str(tmp_path / "appdata"),
           "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    env.update({k: str(v) for k, v in extra.items()})
    return env


def _run(tmp_path, root, *args, overlay):
    r = subprocess.run([sys.executable, str(REPO / "jxl_jpeg_transcoder.py"), str(root),
                        "--workers", "1", *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=900, env=_env(tmp_path, JXLPHOTO_SETTINGS=overlay),
                       stdin=subprocess.DEVNULL)
    return r.returncode, " ".join(((r.stdout or "") + (r.stderr or "")).split())


def _lib(tmp_path, *parts) -> Path:
    p = tmp_path / HOSTILE / "01_Z7"
    for x in parts:
        p = p / x
    p.mkdir(parents=True, exist_ok=True)
    return p


def _jpeg(path: Path, seed: int) -> Path:
    """Gradient + grain (lesson L5); another seed = another photo."""
    from PIL import Image
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:48, 0:64]
    base = np.stack([xx * 3 + 20 + seed * 7, yy * 4 + 30, (xx + yy) * 2 + 40], axis=-1)
    a = (base + rng.integers(0, 12, base.shape)).clip(0, 255).astype(np.uint8)
    Image.fromarray(a).save(str(path), quality=92)
    return path


def _md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def _overlay(tmp_path, section) -> Path:
    p = tmp_path / "overlay 写真 [x].json"
    p.write_text(json.dumps({"jxl_jpeg_transcoder": section}, ensure_ascii=False),
                 encoding="utf-8")
    return p


def _jxls(root: Path):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*.jxl"))


# ======================================== (1) a real recovered copy goes
@real
def test_r8c_recovered_copy_is_left_out_by_its_content(tmp_path):
    """A-058's own case: auto mode 6, the decode writes the recovered JPEGs
    into the renamed EXPORT_JPEG_FOLDER; from the third run on they are
    proven copies (the archive's line is their MD5) and left out: exit 0."""
    ov = _overlay(tmp_path, {"EXPORT_JPEG_FOLDER": BACK})
    jpg = _lib(tmp_path, "_EXPORT", "JPG [a]")
    names = ("DSC_0001 (2).jpg", "DSC_0002 [b].jpg")
    want = {n: _md5(_jpeg(jpg / n, seed=i)) for i, n in enumerate(names)}
    root = jpg.parent.parent
    for i in (1, 2, 3, 4):
        rc, log = _run(tmp_path, root, "--mode", "6", overlay=ov)
        assert rc == 0, (i, log)
        if i >= 3:
            assert PROVEN in log and NOT_PROVEN not in log, (i, log)
    back = jpg.parent / BACK
    assert {p.name: _md5(p) for p in back.glob("*.jpg")} == want
    assert {p.name: _md5(p) for p in jpg.glob("*.jpg")} == want
    assert len(list((jpg.parent / tr.EXPORT_JXL_FOLDER).glob("*.jxl"))) == 2


@real
def test_r8c_reexported_original_recovery_proven_by_the_archive_line(tmp_path):
    """The original re-exported after its recovery (other bytes now): the
    recovered copy is still the archive's own JPEG (its checksums.md5 line),
    so it is left out; the new export meets the archive as before (no
    duplicate abort), and nothing is overwritten."""
    ov = _overlay(tmp_path, {"EXPORT_JPEG_FOLDER": BACK})
    jpg = _lib(tmp_path, "_EXPORT", "JPG [a]")
    a = _jpeg(jpg / "DSC_0001 (2).jpg", seed=1)
    a_md5 = _md5(a)
    root = jpg.parent.parent
    for i in (1, 2):
        rc, log = _run(tmp_path, root, "--mode", "6", overlay=ov)
        assert rc == 0, (i, log)
    back = jpg.parent / BACK / a.name
    jxl = jpg.parent / tr.EXPORT_JXL_FOLDER / "DSC_0001 (2).jxl"
    assert _md5(back) == a_md5 and jxl.exists()
    jxl_md5 = _md5(jxl)
    _jpeg(a, seed=9)                                   # the re-export
    assert _md5(a) != a_md5
    rc, log = _run(tmp_path, root, "--mode", "6", overlay=ov)
    assert rc == 1 and DUP not in log and NOT_ARCHIVED in log, log
    assert PROVEN in log and NOT_PROVEN not in log, log
    assert _md5(back) == a_md5 and _md5(jxl) == jxl_md5


# ================================= (2) another photo of the same name stays
def _same_name_tree(tmp_path, case):
    """(root, overlay, {file: md5}): two DIFFERENT photos of one name whose
    outputs are one JXL, one of them in the setting's folder."""
    if case == "renamed":
        ov = _overlay(tmp_path, {"EXPORT_JPEG_FOLDER": BACK})
        a = _jpeg(_lib(tmp_path, "_EXPORT", "JPG [a]") / "DSC_0001 (2).jpg", seed=1)
        b = _jpeg(_lib(tmp_path, "_EXPORT", BACK) / "DSC_0001 (2).jpg", seed=2)
    else:
        # symmetric (the setting = the user's JPEG folder) with a sibling
        # recipe folder: the review's 'symweb', where the ORIGINAL went
        ov = _overlay(tmp_path, {"EXPORT_JPEG_FOLDER": "JPG 写真"})
        a = _jpeg(_lib(tmp_path, "_EXPORT", "JPG 写真") / "DSC_0001 (2).jpg", seed=1)
        b = _jpeg(_lib(tmp_path, "_EXPORT", "JPG_web [w]") / "DSC_0001 (2).jpg", seed=2)
    files = {a: _md5(a), b: _md5(b)}
    assert len(set(files.values())) == 2
    return a.parent.parent.parent, ov, files


@real
@pytest.mark.parametrize("delete", [False, True], ids=["keep", "delete"])
@pytest.mark.parametrize("case", ["renamed", "symmetric_sibling"])
def test_r8c_another_photo_of_the_same_name_stays_a_source(tmp_path, case, delete):
    """dev12 took the file of the setting's folder for a recovered copy by
    its name: exit 0, that photo never archived (with the symmetric setup,
    the user's original). Now: exit 2 on the duplicate, as dev11, nothing
    written, nothing deleted."""
    root, ov, files = _same_name_tree(tmp_path, case)
    extra = ["--delete-source", "--delete-confirm-off"] if delete else []
    for i in (1, 2):
        rc, log = _run(tmp_path, root, "--mode", "6", *extra, overlay=ov)
        assert rc == 2, (i, log)
        assert DUP in log and NOT_PROVEN in log and PROVEN not in log, (i, log)
        assert _jxls(root) == [], (i, _jxls(root))
        assert {f: _md5(f) for f in files} == files


# ============================================= (3) the symmetric setup
@real
@pytest.mark.parametrize("mode", ["6", "7"])
def test_r8c_symmetric_setup_with_delete_archives_everything(tmp_path, mode):
    """EXPORT_JPEG_FOLDER = the user's own JPEG folder (mode 7: its input
    subfolder too), --delete-source: run 1 archives and deletes, run 2 has
    only archives (left as they are), run 3 archives the new JPEG. Every
    archive's line is its original's MD5."""
    section = {"EXPORT_JPEG_FOLDER": "JPG 写真"}
    if mode == "7":
        section["EXPORT_JPEG_SUBFOLDER"] = "JPG 写真"
    ov = _overlay(tmp_path, section)
    jpg = _lib(tmp_path, "_EXPORT", "JPG 写真")
    md5s = {}
    for i, n in enumerate(("DSC_0001 (2).jpg", "DSC_0002 [b].jpg")):
        md5s[Path(n).stem] = _md5(_jpeg(jpg / n, seed=i))
    archive = jpg.parent / tr.EXPORT_JXL_FOLDER
    root = jpg.parent.parent
    for i in (1, 2, 3):
        if i == 3:
            md5s["DSC_0003 new"] = _md5(_jpeg(jpg / "DSC_0003 new.jpg", seed=5))
        rc, log = _run(tmp_path, root, "--mode", mode, "--delete-source",
                       "--delete-confirm-off", overlay=ov)
        assert rc == 0, (i, log)
        assert DUP not in log and NOT_PROVEN not in log, (i, log)
        assert sorted(p.stem for p in archive.glob("*.jxl")) == sorted(md5s), (i, log)
        assert list(jpg.glob("*.jpg")) == [], (i, log)
    for stem, m in md5s.items():
        assert tr.read_md5_db(archive / f"{stem}.jxl") == m


# ======================================== (4) a db that cannot be read
@real
def test_r8c_unreadable_checksums_keeps_the_file_a_source(tmp_path):
    """The re-export case with checksums.md5 that cannot be read (a folder
    of that name: open() fails, as with a file held by another program): the
    recovered copy is not proven, stays a source, and the run aborts on the
    duplicate. The same db readable again: proven, exit 0."""
    ov = _overlay(tmp_path, {"EXPORT_JPEG_FOLDER": BACK})
    jpg = _lib(tmp_path, "_EXPORT", "JPG [a]")
    a = _jpeg(jpg / "DSC_0001 (2).jpg", seed=1)
    root = jpg.parent.parent
    for i in (1, 2):
        rc, log = _run(tmp_path, root, "--mode", "6", overlay=ov)
        assert rc == 0, (i, log)
    _jpeg(a, seed=9)                                   # the re-export
    db = jpg.parent / tr.EXPORT_JXL_FOLDER / tr.CHECKSUMS_FILENAME
    aside = tmp_path / "checksums aside.md5"
    shutil.move(str(db), str(aside))
    db.mkdir()
    try:
        before = _jxls(root)
        rc, log = _run(tmp_path, root, "--mode", "6", overlay=ov)
        assert rc == 2, log
        assert DUP in log and NOT_PROVEN in log and PROVEN not in log, log
        assert _jxls(root) == before
    finally:
        db.rmdir()
        shutil.move(str(aside), str(db))
    rc, log = _run(tmp_path, root, "--mode", "6", overlay=ov)
    assert rc == 1 and DUP not in log and PROVEN in log and NOT_ARCHIVED in log, log


# ===================== (5) an older db: no self-hash line (the review's)
@real
def test_r8c_db_without_self_hash_lines_is_proven_by_a_reconstruction(tmp_path):
    """A checksums.md5 written before the self-hash lines existed: the
    recovered copy is proven by a real reconstruction of the archive
    (_archive_of's second way), in a dry run too; the same db with the archive
    replaced by another JPEG's under its name proves nothing for a re-exported
    original: exit 2, nothing written."""
    ov = _overlay(tmp_path, {"EXPORT_JPEG_FOLDER": BACK})
    jpg = _lib(tmp_path, "_EXPORT", "JPG [a]")
    a = _jpeg(jpg / "DSC_0001 (2).jpg", seed=1)
    _jpeg(jpg / "DSC_0002 [b].jpg", seed=2)
    root = jpg.parent.parent
    for i in (1, 2):
        rc, log = _run(tmp_path, root, "--mode", "6", overlay=ov)
        assert rc == 0, (i, log)
    archive = jpg.parent / tr.EXPORT_JXL_FOLDER
    db = archive / tr.CHECKSUMS_FILENAME
    lines = db.read_text(encoding="utf-8").splitlines(True)
    assert any(tr.JXL_SELF_HASH_SUFFIX in ln for ln in lines)
    db.write_text("".join(ln for ln in lines if tr.JXL_SELF_HASH_SUFFIX not in ln),
                  encoding="utf-8")
    _jpeg(a, seed=9)                    # re-exported: only the archive proves its copy
    for extra in ((), ("--dry-run",)):
        rc, log = _run(tmp_path, root, "--mode", "6", *extra, overlay=ov)
        assert rc == int(not extra) and DUP not in log and NOT_ARCHIVED in log, (extra, log)
        assert PROVEN in log and NOT_PROVEN not in log, (extra, log)
    # the archive of DSC_0001 replaced by DSC_0002's, the old line kept: the
    # line is still the copy's MD5, the JXL is not its archive
    shutil.copyfile(archive / "DSC_0002 [b].jxl", archive / "DSC_0001 (2).jxl")
    before = {p: _md5(p) for p in root.rglob("*") if p.is_file()}
    rc, log = _run(tmp_path, root, "--mode", "6", overlay=ov)
    assert rc == 2 and DUP in log and NOT_PROVEN in log, log
    assert {p: _md5(p) for p in root.rglob("*") if p.is_file()} == before


# ====================================================== unit (no codecs)
class _Log:
    def __init__(self):
        self.lines = {"info": [], "warning": [], "error": [], "debug": []}
        self.handlers = [object()]

    def __getattr__(self, level):
        if level in self.lines:
            return lambda msg, *a, **k: self.lines[level].append(str(msg))
        raise AttributeError(level)


def test_r8c_unit_the_finder_proves_by_bytes(tmp_path, monkeypatch):
    """In the finder (so the wizard's plan sees what the run does): a twin
    with the other source's bytes goes; one of the same size with other
    bytes, and one alone, stay; a twin changed after its proof is proven
    again (the answer is kept by size and date)."""
    monkeypatch.setattr(tr, "EXPORT_JPEG_FOLDER", BACK)
    monkeypatch.setattr(tr, "EXPORT_JPEG_SUBFOLDER", "")
    monkeypatch.setattr(tr, "_RECOVERED_TWIN_PROOFS", {}, raising=False)
    log = _Log()
    monkeypatch.setattr(tr, "logger", log)
    lib = _lib(tmp_path)
    jpg, back = _lib(tmp_path, "_EXPORT", "JPG [a]"), _lib(tmp_path, "_EXPORT", BACK)
    (jpg / "a (1).jpg").write_bytes(b"\xff\xd8A" * 50)
    (back / "a (1).jpg").write_bytes(b"\xff\xd8A" * 50)          # the same bytes
    (jpg / "b [2].jpg").write_bytes(b"\xff\xd8B" * 50)
    (back / "b [2].jpg").write_bytes(b"\xff\xd8C" * 50)          # same size, other bytes
    (back / "c 写真.jpg").write_bytes(b"\xff\xd8D" * 50)         # no twin
    args = types.SimpleNamespace(mode=6, export_jpeg_folder=None, export_subfolder=None,
                                 output_name=None)
    found = tr.find_jpegs_recursive(lib, args)
    assert back / "a (1).jpg" not in found
    assert {back / "b [2].jpg", back / "c 写真.jpg", jpg / "a (1).jpg",
            jpg / "b [2].jpg"} <= set(found)
    info = " ".join(log.lines["info"])
    assert "Skipped 1 JPEG file(s)" in info and PROVEN in info
    assert f"1 JPEG file(s) in '{BACK.lower()}'" in info and NOT_PROVEN in info
    # the twin rewritten (another size): judged again, not proven
    (back / "a (1).jpg").write_bytes(b"\xff\xd8Z" * 60)
    assert back / "a (1).jpg" in tr.find_jpegs_recursive(lib, args)
    # mode 7 with an input subfolder: nothing judged, nothing read
    monkeypatch.setattr(tr, "_is_recovered_copy",
                        lambda *a, **k: pytest.fail("judged in mode 7 with a subfolder"),
                        raising=False)
    args7 = types.SimpleNamespace(mode=7, export_jpeg_folder=None, export_subfolder="JPG [a]",
                                  output_name=None)
    tr.find_jpegs_recursive(lib, args7)


def test_r8c_unit_the_bytes_are_asked_before_the_archive(tmp_path, monkeypatch):
    """The review's should-fix: a copy with its original's bytes is settled by
    those two reads — the archive (a checksums.md5 parsed per file, a djxl
    reconstruction per file for a db without self-hash lines) is asked only
    for a twin whose original has other bytes now; and the proof says where
    it is while it lasts."""
    monkeypatch.setattr(tr, "EXPORT_JPEG_FOLDER", BACK)
    monkeypatch.setattr(tr, "EXPORT_JPEG_SUBFOLDER", "")
    monkeypatch.setattr(tr, "_RECOVERED_TWIN_PROOFS", {}, raising=False)
    monkeypatch.setattr(tr, "_TWIN_PROOF_TICK_S", 0.0, raising=False)
    log = _Log()
    monkeypatch.setattr(tr, "logger", log)
    lib = _lib(tmp_path)
    jpg, back = _lib(tmp_path, "_EXPORT", "JPG [a]"), _lib(tmp_path, "_EXPORT", BACK)
    (jpg / "a (1).jpg").write_bytes(b"\xff\xd8A" * 50)
    (back / "a (1).jpg").write_bytes(b"\xff\xd8A" * 50)          # the same bytes
    (jpg / "b [2].jpg").write_bytes(b"\xff\xd8B" * 70)           # re-exported
    (back / "b [2].jpg").write_bytes(b"\xff\xd8C" * 50)
    asked = []

    def archive_of(jxl, jpeg):
        asked.append(Path(jpeg))
        return True

    monkeypatch.setattr(tr, "_archive_of", archive_of)
    args = types.SimpleNamespace(mode=6, export_jpeg_folder=None, export_subfolder=None,
                                 output_name=None)
    found = tr.find_jpegs_recursive(lib, args)
    assert asked == [back / "b [2].jpg"]
    assert set(found) == {jpg / "a (1).jpg", jpg / "b [2].jpg"}
    info = " ".join(log.lines["info"])
    assert "1 of 2" in info and "2 of 2" in info, info
    # a source that cannot be read does not stop the archive from being asked
    monkeypatch.setattr(tr, "_RECOVERED_TWIN_PROOFS", {})
    asked.clear()
    real_md5 = tr.md5_of_file

    def md5(p):
        if Path(p).parent == jpg:
            raise OSError("held by another program")
        return real_md5(p)

    monkeypatch.setattr(tr, "md5_of_file", md5)
    tr.find_jpegs_recursive(lib, args)
    assert sorted(asked) == [back / "a (1).jpg", back / "b [2].jpg"]


def test_r8c_unit_a_serve_job_judges_a_swapped_twin_again(tmp_path, monkeypatch):
    """The answers are run state: a twin replaced between two serve jobs by
    another file of the same size and date must not keep the old proof (the
    review's probe; with the name out of _SERVE_FILE_CACHES and main()'s
    clear() gone, a real serve process answered exit 0 for it)."""
    assert "_RECOVERED_TWIN_PROOFS" in tr._SERVE_FILE_CACHES
    monkeypatch.setattr(tr, "EXPORT_JPEG_FOLDER", BACK)
    monkeypatch.setattr(tr, "EXPORT_JPEG_SUBFOLDER", "")
    monkeypatch.setattr(tr, "_RECOVERED_TWIN_PROOFS", {}, raising=False)
    monkeypatch.setattr(tr, "logger", _Log())
    lib = _lib(tmp_path)
    jpg, back = _lib(tmp_path, "_EXPORT", "JPG [a]"), _lib(tmp_path, "_EXPORT", BACK)
    (jpg / "a (1).jpg").write_bytes(b"\xff\xd8A" * 50)
    twin = back / "a (1).jpg"
    twin.write_bytes(b"\xff\xd8A" * 50)
    args = types.SimpleNamespace(mode=6, export_jpeg_folder=None, export_subfolder=None,
                                 output_name=None)
    assert twin not in tr.find_jpegs_recursive(lib, args)
    st = twin.stat()
    twin.write_bytes(b"\xff\xd8Q" * 50)                 # another file, the same size
    os.utime(twin, ns=(st.st_atime_ns, st.st_mtime_ns))  # and the same date
    assert (twin.stat().st_size, twin.stat().st_mtime_ns) == (st.st_size, st.st_mtime_ns)
    for name in tr._SERVE_FILE_CACHES:                  # what _serve_job does per job
        obj = getattr(tr, name)
        if isinstance(obj, (dict, set, list)):
            monkeypatch.setattr(tr, name, type(obj)())
    assert twin in tr.find_jpegs_recursive(lib, args)
