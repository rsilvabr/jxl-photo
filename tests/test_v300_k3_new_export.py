"""3.0.0-dev3 (K3): --new-export replace, a JPEG exported again. Its JXL is the
exact archive of the export before it, so every run refused to replace it until
somebody moved that JXL by hand. Now, when it is surely the same photo, the old
JXL is set aside whole and the new one takes its place."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import types
from pathlib import Path

import numpy as np
import pytest

import test_v300_k3_set_aside as S
from test_v300_k3_set_aside import (ASIDE, ENC, REC, TRA, Image, _env, _exif_write, _flip, _journal,
                                    _look, _main, _old, _pixels, _run, _sums)

pytestmark = S.pytestmark
WHEN = "2024:05:01 10:00:00"


def _jpg(p, seed=1, tone=0, days=3, when=WHEN, sub=None):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    a = np.clip(_pixels(seed, eight=True, w=240, h=180).astype(int) + tone, 0, 255).astype(np.uint8)
    ex = Image.Exif()
    if when:
        ex.get_ifd(0x8769)[36867] = when
    if sub:
        ex.get_ifd(0x8769)[37521] = sub
    Image.fromarray(a).save(p, quality=93, exif=ex)
    return _old(p, days)


def _md5(b):
    return hashlib.md5(b if isinstance(b, bytes) else Path(b).read_bytes()).hexdigest()


def _rebuilt(jxl):
    return subprocess.run(["djxl", "--reconstruct_jpeg", str(jxl), "-", "--output_format=jpeg"],
                          capture_output=True, check=True).stdout


@pytest.fixture
def lib(tmp_path):
    """Three JPEGs packed, then `a.jpg` exported again with other tones."""
    d = tmp_path / "lib" / "旅 [x]"
    for i, n in enumerate("abc"):
        _jpg(d / f"{n}.jpg", i + 1)
    args = [tmp_path / "lib", "--mode", "3", "--force-transcode", "--effort", "1", "--workers",
            "2", "--sync"]
    _run(tmp_path, TRA, *args)
    j = d / "converted_jxl"
    for f in j.glob("*.jxl"):
        _old(f, 1)
    old = types.SimpleNamespace(jpg=(d / "a.jpg").read_bytes(), jxl=(j / "a.jxl").read_bytes(),
                                db=(j / "checksums.md5").read_text("utf-8"))
    _jpg(d / "a.jpg", 1, tone=25, days=0)
    return types.SimpleNamespace(home=tmp_path, d=d, j=j, args=args, old=old,
                                 again=[*args, "--new-export", "replace"])


def _aside_jxls(home):
    return sorted((home / ASIDE).rglob("*.jxl")) if (home / ASIDE).exists() else []


def _state(x):
    return {str(f.relative_to(x.home)): f.read_bytes() for f in (x.home / "lib").rglob("*")
            if f.is_file() and f.name != "jxlphoto_not_perfect.txt"}


def _whole(x):
    """After anything: the old archive exists once, whole, wherever it is; the
    one in the library gives back either JPEG."""
    copies = [f for f in [*_aside_jxls(x.home), *x.j.glob("*.jxl")] if f.read_bytes() == x.old.jxl]
    assert len(copies) == 1, copies
    if (x.j / "a.jxl").exists():
        assert _rebuilt(x.j / "a.jxl") in (x.old.jpg, (x.d / "a.jpg").read_bytes())


@pytest.mark.parametrize("staging", [False, True])
def test_the_old_archive_is_set_aside_and_the_new_one_takes_its_place(lib, staging):
    r = _run(lib.home, TRA, *lib.again, *(["--staging", lib.home / "st"] if staging else []))
    assert _rebuilt(lib.j / "a.jxl") == (lib.d / "a.jpg").read_bytes()
    kept, = _aside_jxls(lib.home)
    assert kept.read_bytes() == lib.old.jxl and _rebuilt(kept) == lib.old.jpg
    # The lines: the new one's in the library, the old one's with the old JXL.
    db = (lib.j / "checksums.md5").read_text("utf-8")
    assert _md5(lib.old.jpg) not in db and _md5(lib.old.jxl) not in db
    assert _md5(lib.d / "a.jpg") in db and _md5(lib.j / "a.jxl") in db
    assert _md5(lib.d / "b.jpg") in db
    beside = (kept.parent / "checksums.md5").read_text("utf-8")
    assert f"{_md5(lib.old.jpg)}  a.jxl" in beside and "b.jxl" not in beside
    folder = next(p for p in kept.parents if (p / S.JOURNAL).exists())
    going, = [e for e in _journal(folder) if e["at"] == "going"]
    assert going["reason"] == "replaced by a new export" and going["kind"] == "jxl"
    assert going["holds_md5"] == _md5(lib.old.jpg)
    assert going["sha256"] == hashlib.sha256(lib.old.jxl).hexdigest()
    assert [e["at"] for e in _journal(folder)] == ["start", "going", "done", "landing", "replaced"]
    assert "New exports: 1" in r.stdout
    assert not list(lib.home.rglob("*.lock")) and not list((lib.home / "lib").rglob("*.tmp"))
    # The next run has nothing to do, with the option or without it.
    before = _state(lib)
    for a in (lib.args, lib.again):
        _run(lib.home, TRA, *a)
    assert _state(lib) == before and len(_aside_jxls(lib.home)) == 1


@pytest.mark.parametrize("mark, ours", [("jxlphoto-origin:raw", False), ("jxlphoto-derived:long:200", True)])
def test_an_export_with_its_origin_written_into_it_is_a_new_export_too(lib, mark, ours):
    """photo-origin-tag writes jxlphoto-origin into the user's own JPEGs: no copy of this toolkit's."""
    subprocess.run(["exiftool", "-q", "-overwrite_original", f"-XMP-dc:Relation={mark}", "a.jpg"], cwd=lib.d, check=True)
    before = _state(lib)
    r = _run(lib.home, TRA, *lib.again, code=int(ours))
    if ours:
        assert "itself a copy this toolkit made" in r.stdout and _state(lib) == before and not _aside_jxls(lib.home)
        return
    assert _rebuilt(lib.j / "a.jxl") == (lib.d / "a.jpg").read_bytes()
    assert [f.read_bytes() for f in _aside_jxls(lib.home)] == [lib.old.jxl]


def test_without_the_option_it_is_refused_as_before(lib):
    before = _state(lib)
    r = _run(lib.home, TRA, *lib.args, code=1)
    assert "lossless archive of a DIFFERENT JPEG" in r.stdout and "exported again" not in r.stdout
    assert _state(lib) == before and not (lib.home / ASIDE).exists()


def _bare_jpg(x):
    _jpg(x.d / "a.jpg", 1, tone=25, days=0, when=None)


def _bare_both(x):
    _jpg(x.d / "a.jpg", 1, when=None)
    for f in (x.j / "a.jxl", x.j / "checksums.md5"):
        f.unlink()
    _run(x.home, TRA, *x.args)
    _old(x.j / "a.jxl", 1)
    _bare_jpg(x)


def _damage(x):
    _flip(x.j / "a.jxl", len(x.old.jxl) - 300)


def _foreign_line(x):
    db = x.j / "checksums.md5"
    db.write_text(db.read_text("utf-8").replace(_md5(x.old.jpg), "0" * 32), "utf-8")


def _made_here(x):
    _exif_write("-XMP-dc:Relation=jxlphoto-derived:long240", x.d / "a.jpg")


def _no_archive(x):
    subprocess.run(["cjxl", str(x.d / "a.jpg"), str(x.j / "a.jxl"), "-d", "1", "-j", "0", "-e",
                    "1"], check=True, capture_output=True)
    _old(x.j / "a.jxl", 1)


def _no_line_other_scene(x):
    (x.j / "checksums.md5").unlink()
    _jpg(x.d / "a.jpg", 9, days=0)


@pytest.mark.parametrize("change, words", [
    (_bare_jpg, "names no capture time"), (_bare_both, "names no capture time"),
    (lambda x: _jpg(x.d / "a.jpg", 1, tone=25, days=0, when="2024:05:01 10:00:01"), "it was taken"),
    (lambda x: _jpg(x.d / "a.jpg", 1, tone=25, days=0, sub="14"), "it was taken"),
    (lambda x: _jpg(x.d / "a.jpg", 9, days=0), "another scene"),
    (_no_line_other_scene, "another scene"), (_damage, None),
    (_foreign_line, "another JPEG than its checksum line"), (_made_here, "this toolkit made"),
    (_no_archive, "not a lossless JPEG archive")],
    ids=["no time", "no time in both", "another second", "a fraction in one only",
         "another scene", "another scene, no line", "damaged", "another line", "our own copy",
         "no archive"])
@pytest.mark.parametrize("dry", [False, True])
def test_what_is_not_sure_is_refused_as_before(lib, change, words, dry):
    change(lib)
    before = _state(lib)
    r = _run(lib.home, TRA, *lib.again, *(["--dry-run"] if dry else []), code=0 if dry else 1)
    assert _state(lib) == before
    assert not _aside_jxls(lib.home)
    assert words is None or words in r.stdout, r.stdout[-3000:]
    assert "would be REPLACED" not in r.stdout


def test_an_archive_without_a_line_is_replaced_too(lib):
    (lib.j / "checksums.md5").unlink()
    _run(lib.home, TRA, *lib.again)
    assert _rebuilt(lib.j / "a.jxl") == (lib.d / "a.jpg").read_bytes()
    assert _aside_jxls(lib.home)[0].read_bytes() == lib.old.jxl


def test_the_same_photo_by_its_fraction_of_a_second(tmp_path):
    d = tmp_path / "lib"
    args = [d, "--mode", "3", "--force-transcode", "--effort", "1", "--sync"]
    _jpg(d / "a.jpg", 1, sub="140")
    _run(tmp_path, TRA, *args)
    _jpg(d / "a.jpg", 1, tone=20, sub="14", days=0)
    _old(d / "converted_jxl" / "a.jxl", 1)
    _run(tmp_path, TRA, *args, "--new-export", "replace")
    assert len(_aside_jxls(tmp_path)) == 1


def test_a_dry_run_says_it_and_does_nothing(lib):
    before = _state(lib)
    r = _run(lib.home, TRA, *lib.again, "--dry-run", "--summary-json")
    assert "a.jpg" in r.stdout and "would be REPLACED: the old one is set aside" in r.stdout
    d = json.loads(re.search(r"##JXLSUM## (.*)", r.stdout)[1])
    assert (d["ok"], d["overwritten"], d["errors"]) == (1, 1, 0)
    assert [v for k, v in d["extras"].items() if k.startswith("Replaced by a new export")] == [1]
    assert _state(lib) == before and not (lib.home / ASIDE).exists()


def test_never_beside_a_delete(lib, monkeypatch):
    before = _state(lib)
    r = _run(lib.home, TRA, *lib.again, "--delete-source", "--delete-confirm-off", code=2)
    assert "cannot be combined with --delete-source" in r.stderr
    assert _state(lib) == before


def test_in_a_cloud_folder_it_is_refused(tmp_path):
    d = tmp_path / "Dropbox" / "x"
    args = [d, "--mode", "3", "--force-transcode", "--effort", "1", "--sync"]
    _jpg(d / "a.jpg", 1)
    _run(tmp_path, TRA, *args)
    _old(d / "converted_jxl" / "a.jxl", 1)
    _jpg(d / "a.jpg", 1, tone=20, days=0)
    r = _run(tmp_path, TRA, *args, "--new-export", "replace", code=1)
    assert "cloud program" in r.stdout and not _aside_jxls(tmp_path)


def test_a_tiff_master_knows_no_such_option():
    r = subprocess.run([sys.executable, str(S.REPO / ENC), ".", "--new-export", "replace"],
                       capture_output=True, text=True, env=dict(os.environ, PYTHONUTF8="1"))
    assert r.returncode == 2 and "unrecognized arguments" in r.stderr


# --- the way back -------------------------------------------------------------------------

def test_back_only_when_the_place_is_free(lib):
    _run(lib.home, TRA, *lib.again)
    kept, = _aside_jxls(lib.home)
    folder = next(p for p in kept.parents if (p / S.JOURNAL).exists())
    new = (lib.j / "a.jxl").read_bytes()
    r = _run(lib.home, ENC, "--set-aside-back", folder, code=1)
    assert "a file lies at its old place" in r.stdout
    assert (lib.j / "a.jxl").read_bytes() == new and kept.exists()
    (lib.j / "a.jxl").unlink()
    _run(lib.home, ENC, "--set-aside-back", folder)      # any script knows the lines
    assert (lib.j / "a.jxl").read_bytes() == lib.old.jxl
    last = [x for x in (lib.j / "checksums.md5").read_text("utf-8").splitlines()
            if x.endswith("  a.jxl")][-1]
    assert last.startswith(_md5(lib.old.jpg))
    assert [f.name for f in folder.iterdir()] == [S.JOURNAL]


# --- a folder of their own ------------------------------------------------------------------

KEEP = " older JXLs, keep"


def _folders(home):
    return sorted(p.parent for p in (home / ASIDE).glob("*/" + S.JOURNAL))


def test_older_jxls_have_a_folder_of_their_own_and_the_journal_says_so(lib):
    r = _run(lib.home, TRA, *lib.again)
    folder, = _folders(lib.home)
    assert folder.name[16:] == KEEP and folder.parent == lib.home / ASIDE
    assert _journal(folder)[0]["at"] == "start" and _journal(folder)[0]["holds"] == "older_jxls"
    line, = [x for x in r.stdout.splitlines() if "NEW EXPORT | a.jxl" in x]
    assert "the only file that still gives that older JPEG back" in line and str(folder) in line
    end, = [x for x in r.stdout.splitlines() if "New exports: 1" in x]
    assert "each the only file that still gives an older JPEG back" in end


def test_a_press_in_the_same_minute_goes_elsewhere(lib, monkeypatch):
    import jxl_jpeg_transcoder as t
    import jxl_photo_common as com

    class Then(com.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 23, 14, 37, 5)
    monkeypatch.setattr(com, "datetime", Then)
    monkeypatch.setattr(com, "_aside_base", lambda p: str(lib.home))
    press = com._aside_new_folder(types.SimpleNamespace(input=lib.d))
    mine = com._AsideForRun(t._G, lib.d)
    assert os.path.basename(press) == "2026-12-23 14-37"
    assert os.path.basename(mine.folder) == "2026-12-23 14-37" + KEEP
    os.makedirs(mine.folder)
    assert os.path.basename(com._AsideForRun(t._G, lib.d).folder) == f"2026-12-23 14-37{KEEP} (2)"


def test_the_two_kinds_never_mix_whatever_a_folder_is_called(lib):
    """By the journal: a list that names a folder of older JXLs is refused, and
    so is a folder of originals for an old JXL."""
    import jxl_jpeg_transcoder as t
    import jxl_photo_common as com
    _run(lib.home, TRA, *lib.again)
    older, = _folders(lib.home)
    older = older.rename(older.with_name("2020-01-01 00-00"))       # somebody renamed it
    out, d = _look(lib.home, TRA, *lib.args)
    d["runs"][0]["folder"] = str(older)
    out.write_text(json.dumps(d), "utf-8")
    before, there = _state(lib), S._names(older)
    r = _run(lib.home, TRA, "--set-aside", out, code=2)
    assert "Nothing was moved" in r.stdout and "older JXLs" in r.stdout
    assert _state(lib) == before and S._names(older) == there
    out, d = _look(lib.home, TRA, *lib.args)
    _run(lib.home, TRA, "--set-aside", out)
    press = Path(d["runs"][0]["folder"])
    assert _journal(press)[0]["holds"] == "originals"
    run = com._AsideForRun(t._G, lib.d)
    run.base, run.folder = str(lib.home), str(press)
    was = (press / S.JOURNAL).read_bytes()
    with pytest.raises(OSError, match="originals"):
        run.open()
    assert (press / S.JOURNAL).read_bytes() == was and run.journal is None


def test_a_second_new_export_on_the_same_day_and_both_ways_back(lib):
    _run(lib.home, TRA, *lib.again)
    second = types.SimpleNamespace(jpg=(lib.d / "a.jpg").read_bytes(), jxl=(lib.j / "a.jxl").read_bytes())
    _jpg(lib.d / "a.jpg", 1, tone=45, days=0)
    _run(lib.home, TRA, *lib.again)
    third = (lib.j / "a.jxl").read_bytes()
    assert _rebuilt(lib.j / "a.jxl") == (lib.d / "a.jpg").read_bytes()
    held = {next(f.rglob("a.jxl")).read_bytes(): f for f in _folders(lib.home)}
    assert set(held) == {lib.old.jxl, second.jxl} and len(_folders(lib.home)) == 2
    for f in held.values():                 # the newest is there: neither goes back over it
        _run(lib.home, TRA, "--set-aside-back", f, code=1)
    assert (lib.j / "a.jxl").read_bytes() == third
    (lib.j / "a.jxl").unlink()
    f = held[second.jxl]
    f = f.rename(f.with_name("my old ones"))        # the journal knows, not the name
    _run(lib.home, TRA, "--set-aside-back", f)
    assert _rebuilt(lib.j / "a.jxl") == second.jpg
    last = [x for x in (lib.j / "checksums.md5").read_text("utf-8").splitlines()
            if x.endswith("  a.jxl")][-1]
    assert last.startswith(_md5(second.jpg))
    _run(lib.home, TRA, "--set-aside-back", held[lib.old.jxl], code=1)
    assert next(held[lib.old.jxl].rglob("a.jxl")).read_bytes() == lib.old.jxl


@pytest.mark.skipif(os.name != "nt", reason="Explorer's limit")
@pytest.mark.parametrize("name, over", [("long", 0), ("long", 1), ("short", 0), ("short", 1)])
def test_a_path_too_long_in_there_is_refused(tmp_path, name, over):
    """With the longer folder name, and for the checksums.md5 (and its lock)
    beside a JXL with a short name. Refused before anything is made."""
    folder = tmp_path / ASIDE / ("2026-12-23 14-37" + KEEP)
    tail = len("\\checksums.md5.lock") if name == "short" else 40
    room = 259 - len(str(folder / "lib")) - 1 - tail + over
    if room < 1:
        pytest.skip("the scratch folder's own path is too long")
    d = tmp_path / "lib" / ("d" * room)
    out = d / ("a.jxl" if name == "short" else "n" * (tail - 5) + ".jxl")
    src = d / (out.stem + ".jpg")
    _jpg(src, 1)
    args = [d, "--mode", "0", "--force-transcode", "--effort", "1", "--sync"]
    _run(tmp_path, TRA, *args)
    old = out.read_bytes()
    _jpg(src, 1, tone=25, days=0)
    r = _run(tmp_path, TRA, *args, "--new-export", "replace", code=1 if over else 0)
    if over:
        assert "too long" in r.stdout and out.read_bytes() == old and not (tmp_path / ASIDE).exists()
    else:
        assert _rebuilt(out) == src.read_bytes()
        kept, = _aside_jxls(tmp_path)
        assert kept.read_bytes() == old and (kept.parent / "checksums.md5").exists()


# --- the order, and what stops it -----------------------------------------------------------

@pytest.fixture
def tra(lib, monkeypatch):
    for k, v in _env(lib.home).items():
        monkeypatch.setenv(k, v)
    import jxl_jpeg_transcoder
    return jxl_jpeg_transcoder


def test_line_then_rename_then_the_new_one(lib, tra, monkeypatch):
    seen = []
    com = tra._common
    write, rename, swap = com._AsideJournal.write, com._HeldFile.rename_to, tra._swap_into_place

    def see(name, real):
        def f(*a, **k):
            seen.append(a[1] if name == "line" else name)
            if name == "new in place":
                assert _aside_jxls(lib.home)[0].read_bytes() == lib.old.jxl
                assert "  a.jxl\n" not in (lib.j / "checksums.md5").read_text("utf-8")
                assert _rebuilt(a[0]) == (lib.d / "a.jpg").read_bytes()
            return real(*a, **k)
        return f
    monkeypatch.setattr(com._AsideJournal, "write", see("line", write))
    monkeypatch.setattr(com._HeldFile, "rename_to", see("rename", rename))
    monkeypatch.setattr(tra, "_swap_into_place", see("new in place", swap))
    _main(tra, *lib.again)
    assert seen == ["start", "going", "rename", "done", "landing", "new in place", "replaced"]


@pytest.mark.parametrize("step", ["prove", "journal", "rename", "lines", "swap"])
def test_a_step_that_fails_leaves_the_library_as_it_was(lib, tra, monkeypatch, step):
    before = _state(lib)
    com = tra._common

    def no(*a, **k):
        raise OSError(28, "made up")
    if step == "prove":
        monkeypatch.setattr(tra, "_jxl_reconstructs_to", lambda *a: False)
    elif step == "journal":
        monkeypatch.setattr(com._AsideJournal, "write", no)
    elif step == "rename":
        monkeypatch.setattr(com._HeldFile, "rename_to", no)
    elif step == "lines":
        real = tra._edit_checksum_lines
        monkeypatch.setattr(tra, "_edit_checksum_lines",
                            lambda p, add=(), drop=False: no() if drop and ASIDE not in str(p)
                            else real(p, add, drop))
    else:
        monkeypatch.setattr(tra, "_swap_into_place", no)
    _main(tra, *lib.again, code=1)
    now = _state(lib)
    db = next(k for k in now if k.endswith("checksums.md5"))
    assert sorted(now.pop(db).splitlines()) == sorted(before.pop(db).splitlines())
    assert now == before and not _aside_jxls(lib.home)


def test_a_file_that_appears_in_the_empty_place_is_not_replaced(lib, tra, monkeypatch):
    real = tra._common._rename_into_place

    def appear(tmp, final, may_replace):
        Path(final).write_bytes(b"another program's")
        return real(tmp, final, may_replace)
    monkeypatch.setattr(tra._common, "_rename_into_place", appear)
    _main(tra, *lib.again, code=1)
    assert (lib.j / "a.jxl").read_bytes() == b"another program's"
    assert _aside_jxls(lib.home)[0].read_bytes() == lib.old.jxl


@pytest.mark.own_process
@pytest.mark.parametrize("staging", [False, True])
def test_killed_between_the_two_steps_the_next_run_says_what_it_found(lib, staging):
    """The process ends right after the old JXL left, before the new one came."""
    code = ("import sys, os, runpy; sys.path.insert(0, sys.argv.pop(1)); import jxl_jpeg_transcoder "
            "as t\nreal = t._set_old_archive_aside\n"
            "def f(p):\n    why = real(p)\n    os._exit(9) if why is None else None\n    return why\n"
            "t._set_old_archive_aside = f; t.main()")
    more = ["--staging", str(lib.home / "st")] if staging else []
    r = subprocess.run([sys.executable, "-c", code, str(S.REPO), *map(str, lib.again), *more],
                       env=_env(lib.home), capture_output=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 9
    assert not (lib.j / "a.jxl").exists()
    _whole(lib)
    r = _run(lib.home, TRA, *lib.again, *more)
    assert "an earlier run was stopped" in r.stdout and str(_aside_jxls(lib.home)[0]) in r.stdout
    assert _rebuilt(lib.j / "a.jxl") == (lib.d / "a.jpg").read_bytes()
    db = (lib.j / "checksums.md5").read_text("utf-8")
    assert _md5(lib.old.jpg) not in db and _md5(lib.d / "a.jpg") in db
    _whole(lib)
    r = _run(lib.home, TRA, *lib.again)
    assert "an earlier run was stopped" not in r.stdout


# --- checksums.md5 cannot be written (S1 of the check of 3.0.0-dev3) ---------------------------

def _db(x):
    return x.j / "checksums.md5"


def _said(r, x):
    """Exit 1, no traceback; the photo is named with a reason. The library
    has a JXL of it, or the words say where the old one lies."""
    out = r.stdout + r.stderr
    assert r.returncode == 1 and "Traceback" not in out, out[-3000:]
    assert [ln for ln in out.splitlines() if "a.jxl" in ln and "checksums.md5" in ln], out[-3000:]
    if not (x.j / "a.jxl").exists():
        assert str(_aside_jxls(x.home)[0]) in out
    _whole(x)


@S.windows
@pytest.mark.parametrize("staging", [False, True])
@pytest.mark.parametrize("how", ["read-only", "open to read", "held", "shared with nobody"])
def test_checksums_that_stay_refused_move_nothing(lib, how, staging):
    more = ["--staging", lib.home / "st"] if staging else []
    before = _state(lib)
    if how == "read-only":
        os.chmod(_db(lib), 0o444)
    else:
        import jxl_photo_common as com

        class Alone(com._HeldFile):
            _SHARE_READ = 0                 # its lines cannot even be read: not "it has none"
        f = (open(_db(lib), "rb") if how == "open to read" else
             (com._HeldFile if how == "held" else Alone)(_db(lib)))
    try:
        for _ in range(2):                  # the next run says it as well
            r = _run(lib.home, TRA, *lib.again, *more, code=1)
            _said(r, lib)
            assert (lib.j / "a.jxl").read_bytes() == lib.old.jxl
            assert not (lib.home / ASIDE).exists()      # nor a folder more at every run
    finally:
        os.chmod(_db(lib), 0o666) if how == "read-only" else f.close()
    assert _state(lib) == before
    shutil.rmtree(lib.home / "st", ignore_errors=True)
    _run(lib.home, TRA, *lib.again, *more)
    assert _rebuilt(lib.j / "a.jxl") == (lib.d / "a.jpg").read_bytes()


@S.windows
def test_checksums_open_for_a_moment_are_waited_for(lib, tra, monkeypatch):
    """A backup has it open when the old JXL is about to leave, and again when
    its line does."""
    import threading
    real, held = tra._common._HeldFile.rename_to, []

    def for_a_moment():
        f = open(_db(lib), "rb")
        held.append(f)
        threading.Timer(0.6, f.close).start()

    def rename_to(self, target):
        real(self, target)
        for_a_moment()
    monkeypatch.setattr(tra._common._HeldFile, "rename_to", rename_to)
    for_a_moment()
    _main(tra, *lib.again)
    assert len(held) == 2
    assert _rebuilt(lib.j / "a.jxl") == (lib.d / "a.jpg").read_bytes()
    assert _md5(lib.old.jpg) not in _db(lib).read_text("utf-8")
    assert _aside_jxls(lib.home)[0].read_bytes() == lib.old.jxl


@S.windows
def test_every_new_jxl_of_many_has_its_lines(tmp_path, monkeypatch):
    """R1: the look whether checksums.md5 can be changed holds it for an instant:
    never while another worker writes its line. (The instant is made longer
    here; as it is, 8 to 10 of 100 lost a line.)"""
    for k, v in _env(tmp_path).items():
        monkeypatch.setenv(k, v)
    import jxl_jpeg_transcoder as t
    d, n = tmp_path / "lib", 40
    px = _pixels(1, eight=True, w=48, h=36).astype(int)
    ex = Image.Exif()
    ex.get_ifd(0x8769)[36867] = WHEN

    def export(tone, days):
        d.mkdir(exist_ok=True)
        for i in range(n):
            Image.fromarray(np.clip(px + i % 20 + tone, 0, 255).astype(np.uint8)).save(
                d / f"p{i:02d}.jpg", quality=93, exif=ex)
            _old(d / f"p{i:02d}.jpg", days)
    args = [d, "--mode", "3", "--force-transcode", "--effort", "1", "--workers", "8", "--sync"]
    export(0, 3)
    _run(tmp_path, TRA, *args)
    for f in d.rglob("*.jxl"):
        _old(f, 1)
    export(9, 0)
    held = t._common._HeldFile

    class Slow(held):
        def close(self):
            if self.path.endswith("checksums.md5"):
                time.sleep(0.02)
            super().close()
    monkeypatch.setattr(t._common, "_HeldFile", Slow)
    _main(t, *args, "--new-export", "replace", "--new-export-yes", n)
    lines = (d / "converted_jxl" / "checksums.md5").read_text("utf-8").splitlines()
    want = sorted(x for i in range(n) for j in [d / "converted_jxl" / f"p{i:02d}.jxl"] for x in (
        f"{_md5(d / f'p{i:02d}.jpg')}  {j.name}", f"{_md5(j)}  {j.name}.jxl-md5"))
    assert sorted(lines) == want and len(_aside_jxls(tmp_path)) == n


@pytest.mark.parametrize("staging", [False, True])
@pytest.mark.parametrize("error", [PermissionError(13, "made up"), OSError(28, "disk full, made up"),
                                   ValueError("made up")], ids=["refused", "full", "a bug"])
def test_its_line_cannot_leave_after_the_old_one_did(lib, tra, monkeypatch, capsys, error, staging):
    real = tra._lines_without
    monkeypatch.setattr(tra, "_CHECKSUMS_PATIENCE_S", 0.2)

    def lines_without(db, names):
        if ASIDE not in str(db):
            raise error
        return real(db, names)
    monkeypatch.setattr(tra, "_lines_without", lines_without)
    before = _state(lib)
    _main(tra, *lib.again, *(["--staging", lib.home / "st"] if staging else []), code=1)
    out = capsys.readouterr().out
    assert _state(lib) == before and not _aside_jxls(lib.home)
    assert "the old JXL is back in its place" in out and "a.jxl" in out
    assert ("open in another program" if isinstance(error, PermissionError) else "made up") in out


def test_nor_can_the_old_one_go_back_then_its_place_is_said(lib, tra, monkeypatch, capsys):
    def no(*a, **k):
        raise PermissionError(13, "made up")
    monkeypatch.setattr(tra, "_CHECKSUMS_PATIENCE_S", 0.1)
    monkeypatch.setattr(tra, "_lines_without", no)
    monkeypatch.setattr(tra._common, "_aside_one_back", lambda *a: ("made up too", False))
    _main(tra, *lib.again, code=1)
    out = capsys.readouterr().out
    kept, = _aside_jxls(lib.home)
    assert kept.read_bytes() == lib.old.jxl and not (lib.j / "a.jxl").exists()
    assert out.count(str(kept)) >= 2 and "lies whole in" in out
    monkeypatch.undo()
    # The next run in that state, with the option or without it, the file
    # still refused: a line, no JXL under the old one's checksum.
    os.chmod(_db(lib), 0o444)
    for args in (lib.again, lib.args, [*lib.args, "--no-md5"],
                 [*lib.again, "--staging", lib.home / "st"]):
        r = _run(lib.home, TRA, *args, code=1 if os.name == "nt" else None)
        if os.name == "nt":
            assert "an earlier run was stopped" in r.stdout
            _said(r, lib)
            assert not (lib.j / "a.jxl").exists()
    os.chmod(_db(lib), 0o666)
    _run(lib.home, TRA, *lib.args)
    assert _md5(lib.old.jpg) not in _db(lib).read_text("utf-8")
    assert f"{_md5(lib.old.jpg)}  a.jxl" in (kept.parent / "checksums.md5").read_text("utf-8")


def _kill_between(x):
    """The state a kill leaves right after the old JXL's rename."""
    code = ("import sys, os; sys.path.insert(0, sys.argv.pop(1)); import jxl_jpeg_transcoder as t\n"
            "c = t._common; real = c._HeldFile.rename_to\n"
            "def f(self, to):\n    real(self, to); os._exit(9)\n"
            "c._HeldFile.rename_to = f; t.main()")
    r = subprocess.run([sys.executable, "-c", code, str(S.REPO), *map(str, x.again)],
                       env=_env(x.home), capture_output=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 9 and not (x.j / "a.jxl").exists()
    assert _md5(x.old.jpg) in _db(x).read_text("utf-8")


@pytest.mark.own_process
@pytest.mark.parametrize("more", [[], ["--no-md5"], ["--new-export", "replace", "--no-md5"],
                                  ["--staging"]], ids=" ".join)
def test_killed_then_a_run_without_the_option(lib, more):
    """m2: the new JXL never stands under the old one's checksum line."""
    _kill_between(lib)
    more = [*more, lib.home / "st"] if more == ["--staging"] else more
    r = _run(lib.home, TRA, *lib.args, *more)
    assert "an earlier run was stopped" in r.stdout and str(_aside_jxls(lib.home)[0]) in r.stdout
    assert _rebuilt(lib.j / "a.jxl") == (lib.d / "a.jpg").read_bytes()
    assert _md5(lib.old.jpg) not in _db(lib).read_text("utf-8")
    _whole(lib)
    r = _run(lib.home, TRA, lib.j, lib.home / "dec", "--mode", "2")
    assert "FAIL" not in r.stdout
    assert (lib.home / "dec" / "a.jpg").read_bytes() == (lib.d / "a.jpg").read_bytes()
    (lib.j / "a.jxl").unlink()              # by hand, later: no run was stopped then
    assert "an earlier run was stopped" not in _run(lib.home, TRA, *lib.args).stdout


@pytest.mark.own_process
def test_killed_then_the_old_ones_journal_is_damaged(lib):
    _kill_between(lib)
    folder, = _folders(lib.home)
    j = folder / S.JOURNAL
    j.write_bytes(j.read_bytes().splitlines(True)[0] + b'{"at": "goi')
    r = _run(lib.home, TRA, *lib.args)
    assert "an earlier run was stopped" in r.stdout and str(_aside_jxls(lib.home)[0]) in r.stdout


def test_an_old_jxl_goes_back_without_the_new_ones_line(lib):
    """The way back: the line in checksums.md5 is the one of the JXL that stands there."""
    _run(lib.home, TRA, *lib.again)
    folder, = _folders(lib.home)
    (lib.j / "a.jxl").unlink()
    if os.name == "nt":
        os.chmod(_db(lib), 0o444)
        r = _run(lib.home, TRA, "--set-aside-back", folder, code=1)
        assert "checksums.md5 at its old place cannot be changed" in r.stdout
        assert "1 stayed" in r.stdout and not (lib.j / "a.jxl").exists()
        os.chmod(_db(lib), 0o666)
    _run(lib.home, TRA, "--set-aside-back", folder)
    db = _db(lib).read_text("utf-8")
    assert (lib.j / "a.jxl").read_bytes() == lib.old.jxl
    assert db.count("  a.jxl\n") == 1 and f"{_md5(lib.old.jpg)}  a.jxl\n" in db
    assert db.count("a.jxl.jxl-md5") == 1 and _md5(lib.old.jxl) in db


# --- what counts as the photo exported again (D2, D3) -------------------------------------------

def _resave(x, change, **kw):
    ex = Image.Exif()
    ex.get_ifd(0x8769)[36867] = WHEN
    change(Image.open(x.d / "a.jpg")).save(x.d / "a.jpg", quality=93, exif=ex, **kw)


@pytest.mark.parametrize("change", [
    lambda im: im.resize((im.width // 2, im.height // 2)), lambda im: im.resize((480, 360)),
    lambda im: im.crop((0, 0, im.width - 2, im.height)),
    lambda im: im.resize((im.width // 2, im.height // 2)).rotate(90, expand=True)],
    ids=["web", "larger", "two columns less", "web, turned"])
def test_another_size_of_the_photo_is_no_new_export(lib, change):
    _resave(lib, change)
    before = _state(lib)
    r = _run(lib.home, TRA, *lib.again, code=1)
    assert _state(lib) == before and not _aside_jxls(lib.home)
    assert "a.jpg" in r.stdout and "240 x 180" in r.stdout and "no new export" in r.stdout


@pytest.mark.parametrize("turn", [90, 270])
def test_turned_by_a_quarter_it_is(lib, turn):
    _resave(lib, lambda im: im.rotate(turn, expand=True))
    _run(lib.home, TRA, *lib.again)
    assert _rebuilt(lib.j / "a.jxl") == (lib.d / "a.jpg").read_bytes()
    assert _aside_jxls(lib.home)[0].read_bytes() == lib.old.jxl


def test_turned_and_of_another_scene_it_is_not(lib):
    _jpg(lib.d / "a.jpg", 9, days=0)
    _resave(lib, lambda im: im.rotate(90, expand=True))
    r = _run(lib.home, TRA, *lib.again, code=1)
    assert "another scene" in r.stdout and not _aside_jxls(lib.home)


@pytest.mark.parametrize("sub, word", [(None, "the same second and the same scene"),
                                       ("00", "the same second and the same scene"),
                                       ("14", "the same moment and the same scene")])
def test_the_words_promise_no_more_than_was_compared(tmp_path, sub, word):
    d = tmp_path / "lib"
    args = [d, "--mode", "3", "--force-transcode", "--effort", "1", "--sync"]
    _jpg(d / "a.jpg", 1, sub=sub)
    _run(tmp_path, TRA, *args)
    _jpg(d / "a.jpg", 1, tone=20, sub=sub, days=0)
    _old(d / "converted_jxl" / "a.jxl", 1)
    r = _run(tmp_path, TRA, *args, "--new-export", "replace")
    line, = [x for x in r.stdout.splitlines() if "NEW EXPORT | a.jxl" in x]
    assert word in line and "surely" not in r.stdout and "same photo" not in r.stdout


# --- what is made from it follows, and what sets aside looks past it ----------------------------

def test_the_smaller_copies_follow_at_the_next_run(lib):
    small, lossy = lib.home / "small", lib.home / "lossy"
    copy = [lib.j, small, "--mode", "0", "--distance", "1", "--effort", "1", "--resize-long", "80",
            "--jbrd-policy", "convert", "--sync"]
    pixels = [lib.d, lossy, "--mode", "0", "--force-convert", "--distance", "1", "--effort", "1",
              "--sync"]
    # As they were before the new export:
    (lib.home / "new.jpg").write_bytes((lib.d / "a.jpg").read_bytes())
    (lib.d / "a.jpg").write_bytes(lib.old.jpg)
    _old(lib.d / "a.jpg")
    _run(lib.home, REC, *copy)
    _run(lib.home, TRA, *pixels)
    first = _sums(small, ".jxl"), _sums(lossy, ".jxl")
    time.sleep(0.05)
    (lib.d / "a.jpg").write_bytes((lib.home / "new.jpg").read_bytes())
    _run(lib.home, TRA, *lib.again)
    _run(lib.home, REC, *copy)
    _run(lib.home, TRA, *pixels)
    second = _sums(small, ".jxl"), _sums(lossy, ".jxl")
    for a, b in zip(first, second):
        assert {k for k in a if a[k] != b[k]} == {"a.jxl"} and set(a) == set(b)


def test_the_look_of_a_job_with_the_option(lib):
    _run(lib.home, TRA, *lib.again)
    out, d = _look(lib.home, TRA, *lib.again)
    assert {p["why"] for p in d["runs"][0]["photos"]} == {""}
    assert not any("new-export" in a for a in d["runs"][0]["args"])


def test_the_wizard_sends_it_and_never_with_a_delete():
    import jxl_photo as wp
    opt = next(o for o in wp.REGISTRY if o.id == "new_export")
    assert opt.directions == frozenset({"jpeg2jxl"}) and "delete_source" in opt.conflicts
    m = wp.InteractiveMenu.__new__(wp.InteractiveMenu)
    m.config = types.SimpleNamespace(config=wp.ToolConfig())

    def cmd(conv, **extra):
        wf = {"origin_format": "jpeg", "dest_format": "jxl", "conversion_type": conv,
              "extra_options": extra, "mode_config": {}}
        return m.build_child_cmd("jxl_jpeg_transcoder.py", "jpeg", "jxl", "in", None, 3, 2, wf, {},
                                 manifest=False, quiet=True)
    c = cmd("transcode_lossless", new_export="replace")
    assert c[c.index("--new-export") + 1] == "replace"
    assert "--new-export" not in cmd("transcode_lossless")
    assert "--new-export" not in cmd("convert_lossy", new_export="replace")
