"""3.0.0-beta2 (VN-0). A run with --new-export replace that was cut after the older JXL
left and before the new one came, and whose JPEG went before the next run: that JXL is the
only file of the photo and lies outside the library. Every run of the transcoder that reads the
folder puts it back, or names it and ends with 1. And ten or more new exports at once, over
half of a step: nothing is replaced by a run that nobody watches."""
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import types
from pathlib import Path

import pytest
import test_v300_k3_set_aside as S
from test_v300_k3_new_export import WHEN, _aside_jxls, _jpg, _md5, _rebuilt
from test_v300_k3_set_aside import (
    ASIDE,
    JOURNAL,
    REC,
    TRA,
    Image,
    _env,
    _main,
    _old,
    _run,
)

pytestmark = [S.pytestmark, pytest.mark.own_process]
KILL = ("import sys, os; sys.path.insert(0, sys.argv.pop(1)); import jxl_jpeg_transcoder as t\n"
        "c = t._common; real = c._HeldFile.rename_to\n"
        "def f(self, to):\n    real(self, to)\n    if str(to).lower().endswith('.jxl'): os._exit(9)\n"
        "c._HeldFile.rename_to = f; t.main()")


@pytest.fixture
def cut(tmp_path):
    """Photos/Alps/{a,b}.jpg packed into JXL/Alps, a.jpg exported again, the run cut."""
    return _library(tmp_path)


def _library(home, names="ab", kill=True, beside=False, code=KILL):
    photos, jxls = home / "Photos", home / "JXL"
    for i, n in enumerate(names):
        _jpg(photos / "Alps" / f"{n}.jpg", i + 1)
    args = [photos, jxls, "--mode", "2", "--keep-folders", "--force-transcode", "--effort", "1",
            "--workers", "2", "--sync"]
    if beside:
        args[1:5] = ["--mode", "3"]
    _run(home, TRA, *args)
    d, j = photos / "Alps", photos / "Alps" / "converted_jxl" if beside else jxls / "Alps"
    for f in j.glob("*.jxl"):
        _old(f, 1)
    x = types.SimpleNamespace(home=home, photos=photos, jxls=jxls, d=d, j=j, args=args, jpg=d / "a.jpg",
                              jxl=j / "a.jxl", old=(j / "a.jxl").read_bytes(), was=(d / "a.jpg").read_bytes(),
                              again=[*args, "--new-export", "replace"])
    _jpg(x.jpg, 1, tone=25, days=0)
    if kill:
        r = subprocess.run([sys.executable, "-c", code, str(S.REPO), *map(str, x.again)], env=_env(home),
                           capture_output=True, stdin=subprocess.DEVNULL, check=False)
        assert r.returncode == 9 and not x.jxl.exists() and _aside_jxls(home)[0].read_bytes() == x.old
    return x


def _journal_file(x):
    f, = (x.home / ASIDE).glob("*/" + JOURNAL)
    return f


def _back(x, r):
    """The older JXL is where it was, whole, once, under its own line, and it was said."""
    assert x.jxl.read_bytes() == x.old and not _aside_jxls(x.home)
    assert f"PUT BACK | {x.jxl}" in r.stdout
    db = (x.j / "checksums.md5").read_text("utf-8")
    assert db.count("  a.jxl\n") == 1 and f"{_md5(x.was)}  a.jxl\n" in db


def _stays(x, r, code):
    kept, = _aside_jxls(x.home)
    assert not x.jxl.exists() and kept.exists()
    line, = [ln for ln in r.stdout.splitlines() if "NOT IN THE LIBRARY" in ln]
    assert f"[{code}]" in line and str(x.jxl) in line and str(kept) in line, line


# --- the JPEG is gone: every run that reads the folder ---------------------------------------

def _decode(x): return [x.jxls, x.home / "out", "--mode", "2", "--keep-folders", "--decode", "--force-transcode"]


RUNS = {"sync": lambda x: x.args, "sync, with the option": lambda x: x.again,
        "auto": lambda x: [a for a in x.args if a != "--force-transcode"],
        "JPEGs back": _decode, "auto over the JXLs": lambda x: [x.jxls, x.home / "out", "--mode", "2", "--keep-folders"],
        "repair": lambda x: [x.jxls, "--repair-jbrd"],
        "only its folder": lambda x: [x.d, x.j, "--mode", "2", "--force-transcode", "--sync"],
        "lossy": lambda x: [x.jxls, x.home / "out", "--mode", "2", "--keep-folders", "--force-convert", "--decode"]}


@pytest.mark.parametrize("run", RUNS)
def test_every_run_that_reads_the_folder_puts_it_back(cut, run):
    cut.jpg.unlink()
    r = _run(cut.home, TRA, *RUNS[run](cut))
    _back(cut, r)
    if run == "JPEGs back":                         # it was back before the run looked for JXLs
        assert (cut.home / "out" / "Alps" / "a.jpg").read_bytes() == cut.was
    r = _run(cut.home, TRA, *RUNS[run](cut))
    assert "PUT BACK" not in r.stdout and "NOT IN THE LIBRARY" not in r.stdout


@pytest.mark.parametrize("run", ["sync", "JPEGs back", "repair"])
def test_a_dry_run_says_it_and_writes_nothing(cut, run):
    cut.jpg.unlink()
    before = _journal_file(cut).read_bytes()
    r = _run(cut.home, TRA, *RUNS[run](cut), "--dry-run")
    assert "The next run puts it back" in r.stdout and str(cut.jxl) in r.stdout
    assert not cut.jxl.exists() and _journal_file(cut).read_bytes() == before


def test_the_quick_look_says_it(cut):
    cut.jpg.unlink()
    r = _run(cut.home, TRA, cut.jxls, "--repair-jbrd", "--dry-run", "--quick", "--answer", cut.home / "a.jsonl",
             code=None)
    assert "The next run puts it back" in r.stdout and not cut.jxl.exists()


def test_all_jpegs_of_the_event_are_gone(cut):
    shutil.rmtree(cut.d)
    _back(cut, _run(cut.home, TRA, *cut.args))


def test_free_up_space_puts_it_back_first(cut):
    cut.jpg.unlink()
    out, _d = S._look(cut.home, TRA, *cut.args)
    assert not cut.jxl.exists()
    _run(cut.home, TRA, "--set-aside", out)
    assert cut.jxl.read_bytes() == cut.old and not (cut.d / "b.jpg").exists()
    assert not _aside_jxls(cut.home)


def test_the_run_counts_it(cut):
    cut.jpg.unlink()
    r = _run(cut.home, TRA, *cut.args, "--summary-json")
    d = json.loads(re.search(r"##JXLSUM## (.*)", r.stdout)[1])
    assert d["extras"]["Older JXLs put back (a run had been stopped)"] == 1 and d["errors"] == 0


# --- not when the JPEG, or anything at the place, is there -------------------------------------

def test_the_jpeg_is_there(cut):
    r = _run(cut.home, TRA, *RUNS["JPEGs back"](cut))
    assert "The JPEG is there" in r.stdout and not cut.jxl.exists() and len(_aside_jxls(cut.home)) == 1
    r = _run(cut.home, TRA, *cut.args)
    assert "an earlier run was stopped" in r.stdout and "NOT IN THE LIBRARY" not in r.stdout
    assert _rebuilt(cut.jxl) == cut.jpg.read_bytes()


@pytest.mark.parametrize("name", ["a.jpeg", "A.JPG", "a.jfif"])
def test_the_jpeg_is_there_under_another_ending(cut, name):
    cut.jpg.rename(cut.d / "x")
    (cut.d / "x").rename(cut.d / name)
    r = _run(cut.home, TRA, *_decode(cut))
    assert "The JPEG is there" in r.stdout and not cut.jxl.exists()


def test_the_jpeg_of_another_folder_of_originals_goes_there(cut):
    """Two folders of originals fill one folder of JXLs."""
    cut.jpg.unlink()
    other = cut.home / "Photos 2"
    _jpg(other / "Alps" / "a.jpg", 7, days=0)
    r = _run(cut.home, TRA, other, *cut.args[1:])
    assert "PUT BACK" not in r.stdout and _rebuilt(cut.jxl) == (other / "Alps" / "a.jpg").read_bytes()
    assert _aside_jxls(cut.home)[0].read_bytes() == cut.old


def test_a_run_of_the_other_folder_of_originals_puts_it_back(cut):
    cut.jpg.unlink()
    other = cut.home / "Photos 2"
    _jpg(other / "Alps" / "z.jpg", 7, days=0)
    _back(cut, _run(cut.home, TRA, other, *cut.args[1:]))


@S.windows
def test_the_jpeg_only_cannot_be_opened(cut):
    with _alone(cut.jpg):
        r = _run(cut.home, TRA, *cut.args, code=1)
    assert "PUT BACK" not in r.stdout and not cut.jxl.exists() and len(_aside_jxls(cut.home)) == 1


@contextlib.contextmanager
def _alone(path):
    import jxl_photo_common as com

    class Alone(com._HeldFile):
        _SHARE_READ = 0
    f = Alone(path)
    try:
        yield
    finally:
        f.close()


@pytest.mark.parametrize("what", ["any file", "a packed JPEG"])
def test_never_over_a_file(cut, what):
    cut.jpg.unlink()
    data = b"another program's" if what == "any file" else (cut.j / "b.jxl").read_bytes()
    cut.jxl.write_bytes(data)
    r = _run(cut.home, TRA, *_decode(cut), code=None)
    assert cut.jxl.read_bytes() == data and len(_aside_jxls(cut.home)) == 1 and "PUT BACK" not in r.stdout
    cut.jxl.unlink()
    r = _run(cut.home, TRA, *cut.args)
    if what == "any file":
        _back(cut, r)
    else:                                   # the owner deleted what had taken the place
        assert not cut.jxl.exists() and "NOT IN THE LIBRARY" not in r.stdout


def test_a_dry_run_writes_no_line_for_what_took_the_place(cut):
    cut.jpg.unlink()
    shutil.copyfile(cut.j / "b.jxl", cut.jxl)
    before = _journal_file(cut).read_bytes()
    _run(cut.home, TRA, *cut.args, "--dry-run")
    assert _journal_file(cut).read_bytes() == before


# --- never what the owner deleted, or what left for another reason ------------------------------

def test_the_owner_deleted_the_photo_after_the_new_one_came(tmp_path):
    x = _library(tmp_path, kill=False)
    _run(x.home, TRA, *x.again)
    x.jpg.unlink()
    x.jxl.unlink()
    r = _run(x.home, TRA, *x.args)
    assert not x.jxl.exists() and "LIBRARY" not in r.stdout and len(_aside_jxls(x.home)) == 1


def _rewrite(x, change):
    f = _journal_file(x)
    lines = [json.loads(ln) for ln in f.read_text("utf-8").splitlines()]
    out = change(lines)
    f.write_text("".join(json.dumps(e) + "\n" for e in (lines if out is None else out)), "utf-8")


def _going(lines): return next(e for e in lines if e["at"] == "going")


@pytest.mark.parametrize("change", [
    lambda ls: _going(ls).update(reason="its event got another name"),
    lambda ls: [ls[0], {"at": "replaced", "source": _going(ls)["source"]}, *ls[1:]],
    lambda ls: ls[0].update(holds="originals"),
    lambda ls: ls[0].pop("holds") and ls[:1]], ids=["another reason", "replaced said first", "originals",
                                                    "a whole journal that names no JXL"])
def test_what_left_for_another_reason_stays_silent(cut, change):
    cut.jpg.unlink()
    _rewrite(cut, change)
    r = _run(cut.home, TRA, *cut.args)
    assert not cut.jxl.exists() and "LIBRARY" not in r.stdout and "PUT BACK" not in r.stdout


def test_the_older_one_deleted_by_hand(cut):
    cut.jpg.unlink()
    _aside_jxls(cut.home)[0].unlink()
    r = _run(cut.home, TRA, *cut.args)
    assert "LIBRARY" not in r.stdout and not cut.jxl.exists()


# --- a doubt is named, and nothing moves ------------------------------------------------------

def _torn(tail):
    def change(x):
        f = _journal_file(x)
        ls = f.read_bytes().splitlines(True)
        f.write_bytes(b"".join(ls[:2]) + tail)
    return change


def _doubt_nothing_to_read(x):
    _journal_file(x).write_bytes(b"")


def _doubt_other_bytes(x):
    f, = _aside_jxls(x.home)
    f.write_bytes(f.read_bytes() + b"x")


def _doubt_disk(x):
    _rewrite(x, lambda ls: ls[0].update(volume=ls[0]["volume"] ^ 5))


@pytest.mark.parametrize("change, code", [
    (_torn(b'{"at": "repl'), "journal"), (_torn(b"\0" * 40), "journal"), (_doubt_nothing_to_read, "journal"),
    (lambda x: _journal_file(x).unlink(), "journal"),
    (lambda x: _rewrite(x, lambda ls: ls[0].update(format=2)), "journal"), (_doubt_disk, "journal"),
    (_doubt_other_bytes, "another_file"),
    (lambda x: _rewrite(x, lambda ls: _going(ls).update(new="Q:\\away\\a.jpg", full="?")), "jpeg_unread"),
    (lambda x: _rewrite(x, lambda ls: _going(ls).update(new_volume=_going(ls)["new_volume"] ^ 5)), "jpeg_unread")],
    ids=["replaced, cut", "zeros", "empty", "no journal", "a later version", "another disk", "other bytes",
         "a drive away", "another disk under the letter"])
def test_a_doubt_is_named_and_nothing_moves(cut, change, code):
    if os.name != "nt" and code == "jpeg_unread":
        pytest.skip("drive letters")
    cut.jpg.unlink()
    change(cut)
    r = _run(cut.home, TRA, *cut.args, "--summary-json", code=1)
    _stays(cut, r, code)
    d = json.loads(re.search(r"##JXLSUM## (.*)", r.stdout)[1])
    assert d["extras"]["Older JXLs that wait in the set-aside folder"] == 1
    assert [e["file"] for e in d["not_perfect"]] == [str(cut.jxl)]
    assert f"[{code}]" in d["not_perfect"][0]["reason"]
    _stays(cut, _run(cut.home, TRA, *_decode(cut), code=1), code)
    _stays(cut, _run(cut.home, TRA, cut.jxls, "--repair-jbrd", code=1), code)
    _stays(cut, _run(cut.home, TRA, *cut.args, "--dry-run"), code)


def test_the_event_was_deleted_its_older_jxl_is_named_in_full_once(cut):
    shutil.rmtree(cut.j)
    shutil.rmtree(cut.d)
    _stays(cut, _run(cut.home, TRA, *cut.args, code=1), "folder_gone")
    for run in (cut.args, _decode(cut), [cut.jxls, "--repair-jbrd"]):
        r = _run(cut.home, TRA, *run)
        assert r.stdout.count("NOT IN THE LIBRARY") == 1 and "still waits, whole" in r.stdout
    assert len(_aside_jxls(cut.home)) == 1 and not cut.j.exists()


def test_the_folder_of_jxls_is_gone_and_this_run_makes_it_again(cut):
    cut.jpg.unlink()
    shutil.rmtree(cut.j)
    r = _run(cut.home, TRA, *cut.args)
    assert cut.jxl.read_bytes() == cut.old and "PUT BACK" in r.stdout and (cut.j / "b.jxl").exists()


def test_the_kill_that_cut_its_own_second_line(cut):
    cut.jpg.unlink()
    _torn(b'{"at": "done", "sou')(cut)
    _back(cut, _run(cut.home, TRA, *cut.args))


# --- the moment of the swap -----------------------------------------------------------------------

BEFORE_SWAP = KILL[:KILL.index("c = t._common")] + "t._swap_into_place = lambda *a, **k: os._exit(9)\nt.main()"
AFTER_SWAP = (KILL[:KILL.index("c = t._common")] + "real = t._swap_into_place\n"
              "def f(*a, **k):\n    real(*a, **k); os._exit(9)\nt._swap_into_place = f\nt.main()")


@pytest.mark.parametrize("staging", [False, True])
def test_the_older_one_never_comes_back_after_the_new_one_landed_and_was_deleted(tmp_path, staging):
    code = AFTER_SWAP if not staging else (
        KILL[:KILL.index("c = t._common")] + "t._new_export_landed = lambda *a: os._exit(9)\nt.main()")
    x = _library(tmp_path, kill=False)
    more = ["--staging", str(tmp_path / "st")] if staging else []
    r = subprocess.run([sys.executable, "-c", code, str(S.REPO), *map(str, x.again), *more],
                       env=_env(x.home), capture_output=True, stdin=subprocess.DEVNULL, check=False)
    assert r.returncode == 9 and _rebuilt(x.jxl) == x.jpg.read_bytes()
    x.jpg.unlink()
    x.jxl.unlink()
    for _ in range(2):
        _stays(x, _run(x.home, TRA, *x.args, code=1), "landing")


def test_cut_right_before_the_swap_is_the_same_doubt_and_the_jpeg_ends_it(tmp_path):
    x = _library(tmp_path, code=BEFORE_SWAP)
    keep = x.jpg.read_bytes()
    x.jpg.unlink()
    _stays(x, _run(x.home, TRA, *x.args, code=1), "landing")
    x.jpg.write_bytes(keep)
    _run(x.home, TRA, *x.args)
    assert _rebuilt(x.jxl) == keep
    x.jpg.unlink()
    x.jxl.unlink()
    assert "LIBRARY" not in _run(x.home, TRA, *x.args).stdout


def test_the_line_of_the_landing_waits_for_no_other_worker(tmp_path, monkeypatch):
    x = _library(tmp_path, kill=False)
    for k, v in _env(x.home).items():
        monkeypatch.setenv(k, v)
    import jxl_jpeg_transcoder as t
    real, seen, held = t._common._AsideJournal.write, [], []

    def write(self, at, **fields):
        seen.append(at)
        if at == "replaced":            # another thread can take the run's lock now: nobody of us holds it
            def take():
                held.append(t._ASIDE_RUN_LOCK.acquire(timeout=5))
                if held[-1]:
                    t._ASIDE_RUN_LOCK.release()
            th = threading.Thread(target=take)
            th.start()
            th.join()
        return real(self, at, **fields)
    monkeypatch.setattr(t._common._AsideJournal, "write", write)
    _main(t, *x.again)
    assert seen == ["start", "going", "done", "landing", "replaced"] and held == [True]


def test_a_swap_that_fails_and_an_older_one_that_cannot_go_back(tmp_path, monkeypatch):
    """Nothing landed, and the journal says so: the next run puts it back."""
    x = _library(tmp_path, kill=False)
    for k, v in _env(x.home).items():
        monkeypatch.setenv(k, v)
    import jxl_jpeg_transcoder as t

    def no(*a, **k):
        raise OSError(28, "made up")
    with monkeypatch.context() as m:
        m.setattr(t, "_swap_into_place", no)
        m.setattr(t._common, "_aside_one_back", lambda *a: ("made up", False))
        _main(t, *x.again, code=1)
    assert not x.jxl.exists()
    x.jpg.unlink()
    _back(x, _run(x.home, TRA, *x.args))


# --- it went back, and then its JPEG turns up again --------------------------------------------------

def test_a_run_without_the_option_ends_what_was_begun(cut):
    keep, st = cut.jpg.read_bytes(), cut.jpg.stat()
    cut.jpg.unlink()
    _back(cut, _run(cut.home, TRA, *_decode(cut)))
    cut.jpg.write_bytes(keep)
    os.utime(cut.jpg, ns=(st.st_atime_ns, st.st_mtime_ns))
    dry = _run(cut.home, TRA, *cut.args, "--dry-run")
    assert dry.stdout.count("| would be REPLACED: the old one") == 1
    _run(cut.home, TRA, *cut.args)
    assert _rebuilt(cut.jxl) == keep and [f.read_bytes() for f in _aside_jxls(cut.home)] == [cut.old]
    # The owner's own way back is no run's: it stays, and the JPEG is refused as ever.
    cut.jxl.unlink()
    folder = next(p for p in _aside_jxls(cut.home)[0].parents if (p / JOURNAL).exists())
    _run(cut.home, TRA, "--set-aside-back", folder)
    r = _run(cut.home, TRA, *cut.args, code=1)
    assert cut.jxl.read_bytes() == cut.old and "it went back" not in r.stdout


def _came_again(x):
    """The JPEG gone, the older one back by a run, that JPEG there again, its JXL made."""
    keep, st = x.jpg.read_bytes(), x.jpg.stat()
    x.jpg.unlink()
    _run(x.home, TRA, *_decode(x))
    x.jpg.write_bytes(keep)
    os.utime(x.jpg, ns=(st.st_atime_ns, st.st_mtime_ns))


@pytest.mark.parametrize("line", [True, False], ids=["its line", "no line"])
def test_a_lossy_run_takes_no_leave_from_the_cut_one(cut, line):
    """Only a run that packs sets the older one aside. A lossy one said it did, and wrote over it."""
    _came_again(cut)
    if not line:
        (cut.j / "checksums.md5").unlink()
    lossy = ["--force-convert" if a == "--force-transcode" else a for a in cut.args]
    for more in ([], ["--overwrite"], ["--new-export", "replace"]):
        r = _run(cut.home, TRA, *(a for a in lossy if a != "--sync" or "--overwrite" not in more), *more, code=1)
        assert cut.jxl.read_bytes() == cut.old and not _aside_jxls(cut.home)
        assert "set aside whole" not in r.stdout and "makes the new one" not in r.stdout
    assert "REPLACED" not in _run(cut.home, TRA, *lossy, "--dry-run", code=None).stdout
    _run(cut.home, TRA, *cut.args)              # and the run that packs still ends what was begun
    assert _rebuilt(cut.jxl) == cut.jpg.read_bytes()
    assert [f.read_bytes() for f in _aside_jxls(cut.home)] == [cut.old]


def test_put_back_by_the_owner_it_stays_also_when_that_folder_is_deleted(cut):
    _came_again(cut)
    _run(cut.home, TRA, *cut.args)
    folder = next(p for p in _aside_jxls(cut.home)[0].parents if (p / JOURNAL).exists())
    cut.jxl.unlink()
    _run(cut.home, TRA, "--set-aside-back", folder)
    shutil.rmtree(folder)
    _run(cut.home, TRA, *cut.args, code=1)
    assert cut.jxl.read_bytes() == cut.old and not _aside_jxls(cut.home)


def test_a_swap_that_failed_does_not_use_it_up(cut, monkeypatch):
    _came_again(cut)
    for k, v in _env(cut.home).items():
        monkeypatch.setenv(k, v)
    import jxl_jpeg_transcoder as t

    def no(*a, **k):
        raise OSError(28, "made up")
    with monkeypatch.context() as m:
        m.setattr(t, "_swap_into_place", no)
        _main(t, *cut.args, code=1)
    assert cut.jxl.read_bytes() == cut.old
    _run(cut.home, TRA, *cut.args)
    assert _rebuilt(cut.jxl) == cut.jpg.read_bytes()


@pytest.mark.parametrize("began", [True, False])
def test_a_jxl_without_a_line(tmp_path, began):
    """One that a run put back: what was begun is ended, as with a line. Any other: refused as ever."""
    x = _library(tmp_path, kill=False)
    (x.j / "checksums.md5").unlink()
    if began:
        subprocess.run([sys.executable, "-c", KILL, str(S.REPO), *map(str, x.again)], env=_env(x.home),
                       capture_output=True, stdin=subprocess.DEVNULL, check=False)
        assert not x.jxl.exists()
        _came_again(x)
    _run(x.home, TRA, *x.args, code=0 if began else 1)
    assert _rebuilt(x.jxl) == (x.jpg.read_bytes() if began else x.was)


def test_another_photo_of_that_name_gets_no_advice_that_would_not_help(cut):
    cut.jpg.unlink()
    _run(cut.home, TRA, *_decode(cut))
    _jpg(cut.jpg, 9, days=0, when="2025:01:01 08:00:00")
    r = _run(cut.home, TRA, *cut.args, code=1)
    assert "makes the new one" not in r.stdout and cut.jxl.read_bytes() == cut.old


def test_another_export_than_the_one_begun_is_named_with_the_way_on(cut):
    cut.jpg.unlink()
    _run(cut.home, TRA, *_decode(cut))
    _jpg(cut.jpg, 1, tone=40, days=0)
    r = _run(cut.home, TRA, *cut.args, code=1)
    assert cut.jxl.read_bytes() == cut.old and "it went back: --new-export replace makes the new one" in r.stdout
    _run(cut.home, TRA, *cut.again)
    assert _rebuilt(cut.jxl) == cut.jpg.read_bytes()


# --- a set-aside folder that cannot be listed ----------------------------------------------------------

@contextlib.contextmanager
def _denied(folder):
    who = f"{os.environ['USERDOMAIN']}\\{os.environ['USERNAME']}"
    subprocess.run(["icacls", str(folder), "/deny", f"{who}:(RD)"], check=True, capture_output=True)
    try:
        yield
    finally:
        subprocess.run(["icacls", str(folder), "/remove:d", who], check=True, capture_output=True)


@S.windows
def test_who_never_used_the_option_gets_one_line_and_the_exit_code_of_before(tmp_path):
    x = _library(tmp_path, kill=False)
    x.jpg.write_bytes(x.was)
    _old(x.jpg)
    _jpg(x.d / "new.jpg", 5)
    top = tmp_path / ASIDE
    top.mkdir()
    with _denied(top):
        r = _run(x.home, TRA, *x.args)
        assert len([ln for ln in r.stdout.splitlines() if "cannot be looked into" in ln and str(top) in ln]) == 1
        r = _run(x.home, TRA, *x.again, "--summary-json", code=1)
        d = _sum(r)
        assert [e["file"] for e in d["not_perfect"]] == [str(top)] and "[shut]" in d["not_perfect"][0]["reason"]


# --- several runs at once -------------------------------------------------------------------------------

def test_held_at_the_start_and_free_at_the_end_is_not_named(cut, monkeypatch):
    for k, v in _env(cut.home).items():
        monkeypatch.setenv(k, v)
    import jxl_jpeg_transcoder as t
    cut.jpg.unlink()
    real, calls = t._common._aside_locked, []

    @contextlib.contextmanager
    def locked(top):
        calls.append(1)
        if len(calls) == 1:
            raise OSError("another run is setting originals aside")
        with real(top):
            yield
    monkeypatch.setattr(t._common, "_aside_locked", locked)
    _main(t, *cut.args)
    assert cut.jxl.read_bytes() == cut.old and len(calls) == 2


@S.windows
@pytest.mark.parametrize("what", ["the older one", "checksums.md5", "the lock"])
def test_held_elsewhere_it_is_named_and_the_next_run_does_it(cut, what):
    cut.jpg.unlink()
    top = cut.home / ASIDE
    if what == "the lock":
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import jxl_photo_common as c\n"
                "with c._aside_locked(sys.argv[2]):\n    print('held', flush=True); sys.stdin.read()")
        p = subprocess.Popen([sys.executable, "-c", code, str(S.REPO), str(top)], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, text=True)
        assert p.stdout.readline() == "held\n"
    elif what == "checksums.md5":
        # Its line of the older one is out already, and must come in again.
        db = cut.j / "checksums.md5"
        db.write_text("".join(x for x in db.read_text("utf-8").splitlines(True) if "a.jxl" not in x), "utf-8")
        os.chmod(db, 0o444)
    else:
        f = _aside_jxls(cut.home)[0].open("rb")
    try:
        r = _run(cut.home, TRA, *cut.args, code=1)
        _stays(cut, r, "busy" if what == "the lock" else "refused")
    finally:
        if what == "the lock":
            p.communicate("")
        elif what == "checksums.md5":
            os.chmod(cut.j / "checksums.md5", 0o666)
        else:
            f.close()
    _back(cut, _run(cut.home, TRA, *cut.args))


def test_two_older_ones_for_one_place_the_newest_decides(cut):
    cut.jpg.unlink()
    first = _journal_file(cut).parent
    second = first.with_name("2099-01-01 10-00 older JXLs, keep")
    shutil.copytree(first, second)
    newer = (cut.j / "b.jxl").read_bytes()
    next(second.rglob("a.jxl")).write_bytes(newer)
    lines = [json.loads(ln) for ln in (second / JOURNAL).read_text("utf-8").splitlines()]
    lines[0]["when"] = "2099-01-01T10:00:00"
    _going(lines).update(sha256=hashlib.sha256(newer).hexdigest())
    (second / JOURNAL).write_text("".join(json.dumps(e) + "\n" for e in lines), "utf-8")
    r = _run(cut.home, TRA, *cut.args)
    assert r.stdout.count("PUT BACK") == 1 and cut.jxl.read_bytes() == newer
    r = _run(cut.home, TRA, *cut.args)
    assert "PUT BACK" not in r.stdout and cut.jxl.read_bytes() == newer
    assert [f.read_bytes() for f in _aside_jxls(cut.home)] == [cut.old]


def test_names_that_differ_by_capitals(cut):
    cut.jpg.unlink()
    if os.name != "nt":
        pytest.skip("a rule of Windows")
    r = _run(cut.home, TRA, str(cut.photos).upper(), str(cut.jxls).upper(), *cut.args[2:])
    assert cut.jxl.read_bytes() == cut.old and "PUT BACK" in r.stdout


@pytest.mark.parametrize("beside", [False, True], ids=["JXLs in a folder of their own", "JXLs in the event"])
def test_the_event_was_renamed_the_photo_gets_its_jxl_there_and_nothing_is_named(tmp_path, beside):
    x = _library(tmp_path, beside=beside)
    new = x.d.rename(x.photos / "Alps, Zermatt")
    for _ in range(3):
        r = _run(x.home, TRA, *x.args)
        assert "LIBRARY" not in r.stdout and "PUT BACK" not in r.stdout
    jxl = new / "converted_jxl" / "a.jxl" if beside else x.jxls / new.name / "a.jxl"
    assert _rebuilt(jxl) == (new / "a.jpg").read_bytes() and _aside_jxls(x.home)[0].read_bytes() == x.old
    r = _run(x.home, TRA, x.photos if beside else x.jxls, x.home / "out", "--mode", "2", "--keep-folders", "--decode")
    assert "LIBRARY" not in r.stdout and "PUT BACK" not in r.stdout             # it is over, for any run


def _of_beta1(x):
    """Its line as beta 1 writes it: no sum of the JPEG, no number of its disk, no landing."""
    _rewrite(x, lambda ls: [{k: v for k, v in e.items() if k not in ("new_md5", "new_volume")}
                            for e in ls if e["at"] != "landing"])


def _rated(x):
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-XMP:Rating=4", "a.jpg"], check=True, cwd=x.d)


@pytest.mark.parametrize("change", [_of_beta1, _rated, lambda x: (_of_beta1(x), _rated(x))],
                         ids=["beta 1", "rated since", "both"])
@pytest.mark.parametrize("beside", [False, True], ids=["JXLs in a folder of their own", "JXLs in the event"])
def test_a_renamed_event_and_the_photo_known_by_its_picture(tmp_path, beside, change):
    x = _library(tmp_path, beside=beside)
    change(x)
    new = x.d.rename(x.photos / "Alps, Zermatt")
    for _ in range(3):
        r = _run(x.home, TRA, *x.args)
        assert "LIBRARY" not in r.stdout and "PUT BACK" not in r.stdout
    jxl = new / "converted_jxl" / "a.jxl" if beside else x.jxls / new.name / "a.jxl"
    assert _rebuilt(jxl) == (new / "a.jpg").read_bytes() and _aside_jxls(x.home)[0].read_bytes() == x.old
    r = _run(x.home, TRA, x.photos if beside else x.jxls, x.home / "out", "--mode", "2", "--keep-folders", "--decode")
    assert "LIBRARY" not in r.stdout and "PUT BACK" not in r.stdout


def test_a_renamed_event_and_another_photo_of_that_name_is_named_in_full_once(tmp_path):
    x = _library(tmp_path, beside=True)
    new = x.d.rename(x.photos / "Alps, Zermatt")
    _jpg(new / "a.jpg", 9, days=0, when="2025:01:01 08:00:00")
    _stays(x, _run(x.home, TRA, *x.args, "--dry-run"), "folder_gone")       # (a look is no first time)
    _stays(x, _run(x.home, TRA, *x.args, code=1), "folder_gone")
    for _ in range(2):
        r = _run(x.home, TRA, *x.args, "--summary-json")
        line, = [ln for ln in r.stdout.splitlines() if "NOT IN THE LIBRARY" in ln]
        assert "move it to where you want it" in line and str(_aside_jxls(x.home)[0]) in line
        assert not _sum(r)["not_perfect"] and not _sum(r)["extras"]
    assert _aside_jxls(x.home)[0].read_bytes() == x.old


def test_a_folder_that_this_run_does_not_read_is_no_matter_of_it(cut):
    cut.jpg.unlink()
    other = cut.home / "Other"
    _jpg(other / "z.jpg", 7)
    r = _run(cut.home, TRA, other, "--mode", "3", "--force-transcode", "--effort", "1")
    assert "LIBRARY" not in r.stdout and not cut.jxl.exists()


@pytest.mark.parametrize("at", ["lines", "rename", "journal"])
def test_cut_while_it_goes_back(cut, at):
    cut.jpg.unlink()
    code = {"lines": "c._aside_lines_home = lambda *a, r=c._aside_lines_home: (r(*a), os._exit(9))",
            "rename": "c._HeldFile.rename_to = lambda s, t, r=c._HeldFile.rename_to: (r(s, t), os._exit(9))",
            "journal": "c._aside_lines_leave = lambda *a: os._exit(9)"}[at]
    code = ("import sys, os; sys.path.insert(0, sys.argv.pop(1)); import jxl_jpeg_transcoder as t; "
            f"c = t._common\n{code}\nt.main()")
    r = subprocess.run([sys.executable, "-c", code, str(S.REPO), *map(str, cut.args)], env=_env(cut.home),
                       capture_output=True, stdin=subprocess.DEVNULL, check=False)
    assert r.returncode == 9
    copies = [f for f in [*_aside_jxls(cut.home), *cut.j.glob("*.jxl")] if f.read_bytes() == cut.old]
    assert len(copies) == 1
    r = _run(cut.home, TRA, *cut.args)
    assert cut.jxl.read_bytes() == cut.old and not _aside_jxls(cut.home)
    assert f"{_md5(cut.was)}  a.jxl\n" in (cut.j / "checksums.md5").read_text("utf-8")


def test_nothing_was_ever_set_aside_nothing_is_read(tmp_path, monkeypatch):
    x = _library(tmp_path, kill=False)
    for k, v in _env(x.home).items():
        monkeypatch.setenv(k, v)
    import jxl_jpeg_transcoder as t
    monkeypatch.setattr(t._common, "_aside_cut_of", lambda f, *a, r=t._common._aside_cut_of: (
        pytest.fail(f"read {f}") if str(x.home) in str(f) else r(f, *a)))
    monkeypatch.setattr(t, "_planned_pairs", lambda *a, **k: pytest.fail("planned twice"))
    _main(t, *x.args, code=1)


# --- ten or more, and over half ------------------------------------------------------------------

def _many(home, new, same, folder="Alps", photos=None, data=False):
    """`new` JPEGs exported again (or only given a title) and `same` that are as they were, all
    packed before; the arguments of the run."""
    photos = photos or home / "Photos"
    ex = Image.Exif()
    ex.get_ifd(0x8769)[36867] = WHEN
    d = photos / folder
    d.mkdir(parents=True, exist_ok=True)
    a = S._pixels(1, eight=True, w=48, h=36).astype(int)
    for i in range(new + same):
        Image.fromarray((a // 2 + i).astype("uint8")).save(d / f"p{i:02d}.jpg", quality=93, exif=ex)
        _old(d / f"p{i:02d}.jpg")
    args = [photos, "--mode", "3", "--force-transcode", "--effort", "1", "--workers", "4", "--sync"]
    _run(home, TRA, *args)
    for f in photos.rglob("*.jxl"):
        _old(f, 1)
    for i in range(new):
        if data:
            if not i:
                subprocess.run(["exiftool", "-q", "-overwrite_original", "-XMP:Rating=3", "-IPTC:Keywords=x",
                                "-ext", "jpg", str(d)], check=True, stdin=subprocess.DEVNULL)
        else:
            Image.fromarray((a // 2 + i + 60).astype("uint8")).save(d / f"p{i:02d}.jpg", quality=93, exif=ex)
        _old(d / f"p{i:02d}.jpg", 0)
    return args


def _sum(r):
    return json.loads(re.search(r"##JXLSUM## (.*)", r.stdout)[1])


REPLACE = ("--new-export", "replace", "--summary-json")


@pytest.mark.parametrize("new, same, goes", [(9, 0, True), (10, 10, True), (10, 9, False), (12, 0, False)])
def test_ten_or_more_and_over_half_stay(tmp_path, new, same, goes):
    args = _many(tmp_path, new, same)
    before = S._sums(tmp_path / "Photos", ".jxl")
    dry = _run(tmp_path, TRA, *args, *REPLACE, "--dry-run")
    r = _run(tmp_path, TRA, *args, *REPLACE, code=0 if goes else 1)
    now, d = S._sums(tmp_path / "Photos", ".jxl"), _sum(r)
    assert _sum(dry)["extras"] == d["extras"] and _sum(dry)["errors"] == d["errors"]
    if goes:
        assert sum(now[k] != before[k] for k in now) == new == len(_aside_jxls(tmp_path))
        assert d["extras"]["Replaced by a new export (the old JXL set aside)"] == new
        return
    assert now == before and not (tmp_path / ASIDE).exists() and d["errors"] == new and not d["extras"]
    assert f"--run-preset NAME --new-export-yes {new})" in r.stdout and "a later run replaces them" in r.stdout
    assert f"NOT REPLACED: {new} of the {new + same} JXLs" in r.stdout and "DIFFERENT source" not in r.stdout
    assert len(d["not_perfect"]) == new and all("[most]" in e["reason"] for e in d["not_perfect"])
    r = _run(tmp_path, TRA, *args, *REPLACE, "--new-export-yes", new - 1, code=1)
    assert S._sums(tmp_path / "Photos", ".jxl") == before
    _run(tmp_path, TRA, *args, *REPLACE, "--new-export-yes", new)
    assert len(_aside_jxls(tmp_path)) == new


def test_the_rest_of_the_run_is_done(tmp_path):
    args = _many(tmp_path, 12, 0)
    _jpg(tmp_path / "Photos" / "Alps" / "new.jpg", 5)
    r = _run(tmp_path, TRA, *args, *REPLACE, code=1)
    assert (tmp_path / "Photos" / "Alps" / "converted_jxl" / "new.jxl").exists() and _sum(r)["ok"] == 1


def test_only_new_dates_are_no_new_exports(tmp_path):
    args = _many(tmp_path, 0, 14)
    for f in (tmp_path / "Photos" / "Alps").glob("*.jpg"):
        _old(f, 0)
    r = _run(tmp_path, TRA, *args, *REPLACE)
    assert "NOT REPLACED" not in r.stdout and not (tmp_path / ASIDE).exists()


@pytest.mark.parametrize("new", [3, 12])
def test_only_the_data_changed_has_a_word_of_its_own(tmp_path, new):
    args = _many(tmp_path, new, 0, data=True)
    r = _run(tmp_path, TRA, *args, *REPLACE, code=0 if new < 10 else 1)
    d = _sum(r)
    if new < 10:
        assert d["extras"]["Of these, only the photo's data changed"] == new
        assert r.stdout.count("only the data changed (rating, keywords)") == new
    else:
        assert all("[only_data]" in e["reason"] for e in d["not_perfect"]) and len(d["not_perfect"]) == new


@pytest.mark.parametrize("more, words", [
    (["--new-export-yes", "5"], "only beside --new-export replace"), (["--new-export-yes", "0", *REPLACE], "takes the number"),
    ([*REPLACE, "--new-export-step", "x"], "own word")])
def test_words_that_are_refused(tmp_path, more, words):
    _jpg(tmp_path / "p" / "a.jpg", 1)
    r = _run(tmp_path, TRA, tmp_path / "p", "--mode", "3", *more, code=2)
    assert words in r.stderr


def test_the_smaller_copies_know_no_such_word():
    r = subprocess.run([sys.executable, str(S.REPO / REC), ".", "--new-export-yes", "3"], capture_output=True, text=True,
                       check=False)
    assert r.returncode == 2


# --- a preset of the wizard: the step is its whole list ---------------------------------------------

@pytest.fixture
def app(tmp_path):
    """The scripts in a folder of their own, with the presets of this test."""
    d = tmp_path / "app"
    d.mkdir()
    for f in S.REPO.glob("jxl_*.py"):
        shutil.copy2(f, d)

    def run(rows, *args, code=0, csv=None, **more):
        (tmp_path / "list.csv").write_text(csv or "Source,Destination,Mode\n" + "".join(
            f'"{r}","{r}",3\n' for r in rows), "utf-8")
        preset = {"last_input_dir": str(rows[0]), "last_origin_format": "jpeg", "last_dest_format": "jxl",
                  "last_output_mode": 99 if len(rows) > 1 else 3, "last_workers": 4, "last_effort": 1,
                  "last_conversion_type": "transcode_lossless", "last_expert_flags": "", "last_mode_config": {},
                  "last_manifest_path": str(tmp_path / "list.csv"), "last_extra_options": {"new_export": "replace"},
                  **more}
        (d / ".jxl_tools_config.json").write_text(json.dumps({"presets": {"M": preset}}), "utf-8")
        r = subprocess.run([sys.executable, str(d / "jxl_photo.py"), "--run-preset", "M", *map(str, args)],
                           env=_env(tmp_path), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=300, check=False)
        assert r.returncode == code, (r.returncode, r.stdout[-4000:], r.stderr[-2000:])
        return r

    def event(name, new, same):
        _many(tmp_path / "work", new, same, folder=".", photos=tmp_path / name)
        return tmp_path / name
    return types.SimpleNamespace(run=run, event=event, home=tmp_path)


def _told(app):
    """The wizard's summary as the window reads it."""
    from gui.summary import read_summary
    f = max((app.home / "_logs").rglob("*.log"), key=lambda f: ("jxl_photo" in str(f.parent), f.stat().st_mtime_ns))
    return read_summary(f.read_text("utf-8"))


def test_nine_in_each_of_three_events_are_too_many(app):
    rows = [app.event(n, 9, 0) for n in ("A", "B", "C")]
    r = app.run(rows, code=1)
    assert not _aside_jxls(app.home) and r.stdout.count("NOT REPLACED: 27 of the 27 JXLs") == 3
    d = _told(app)
    assert len(d["items"]) == 27 and all("[most]" in i["why"] for i in d["items"]) and "new_exports" not in d
    app.run(rows, "--new-export-yes", 26, code=1)
    assert not _aside_jxls(app.home)
    app.run(rows, "--new-export-yes", 27)
    assert len(_aside_jxls(app.home)) == 27 and _told(app)["new_exports"] == 27


@pytest.mark.parametrize("owner", [2, None], ids=["its JPEG is of the third line", "nothing says whose"])
def test_one_that_waits_is_named_once_by_the_line_it_belongs_to(app, owner):
    """Four events into one folder of JXLs: it is one JXL, not four."""
    out, rows = app.home / "J", [app.home / f"E{n}" for n in range(4)]
    for n, r in enumerate(rows):
        _jpg(r / f"p{n}.jpg", n + 1)
        _run(app.home, TRA, r, out, "--mode", "2", "--force-transcode", "--effort", "1")
    for f in out.glob("*.jxl"):
        _old(f, 1)
    _jpg(rows[2] / "p2.jpg", 3, tone=25, days=0)
    r = subprocess.run([sys.executable, "-c", KILL, str(S.REPO), str(rows[2]), str(out), "--mode", "2", "--sync",
                        "--force-transcode", "--effort", "1", *REPLACE], env=_env(app.home), capture_output=True,
                       stdin=subprocess.DEVNULL, check=False)
    assert r.returncode == 9
    (rows[2] / "p2.jpg").unlink()
    _jpg(rows[2] / "other.jpg", 9)
    j, = (app.home / ASIDE).glob("*/" + JOURNAL)
    if owner is None:
        j.unlink()
    else:
        j.write_bytes(j.read_bytes() + b'{"at": "repl')
    csv = "Source,Destination,Mode\n" + "".join(f'"{r}","{out}",2\n' for r in rows)
    for more in ([], ["--dry-run"]):
        r = app.run(rows, *more, code=0 if more else 1, csv=csv)
        d = _told(app)
        assert d["waiting"] == 1 and [Path(i["file"]) for i in d["items"]] == [out / "p2.jxl"], d["items"]
        assert d["items"][0]["row"] == (owner or 0) + 1
        assert more or [x["state"] for x in d["rows"]] == ["failed" if n == (owner or 0) else "ok" for n in range(4)]


def test_one_event_exported_again_as_a_whole_is_none(app):
    rows = [app.event("A", 12, 0), app.event("B", 0, 14)]
    assert app.run(rows, "--dry-run").stdout.count("| would be REPLACED: the old one") == 12
    app.run(rows)
    assert len(_aside_jxls(app.home)) == 12


def test_new_dates_are_counted_by_their_bytes(app):
    rows = [app.event("A", 2, 0), app.event("B", 0, 14)]
    for f in rows[1].glob("*.jpg"):
        _old(f, 0)
    r = app.run(rows)
    assert "counting first how many were exported again" in r.stdout and len(_aside_jxls(app.home)) == 2


def test_a_preset_of_one_folder(app):
    a = app.event("A", 12, 0)
    app.run([a], code=1)
    assert not _aside_jxls(app.home)
    app.run([a], "--new-export-yes", 12, code=2, last_extra_options={})
    app.run([a], code=2, last_expert_flags="--new-export-yes 12")
    assert not _aside_jxls(app.home)
    app.run([a], "--new-export-yes", 12)
    assert len(_aside_jxls(app.home)) == 12


@pytest.mark.parametrize("own", ["--new-export replace", "--new-export=replace"])
def test_the_yes_counts_for_the_option_among_the_expert_flags_too(app, own):
    a = app.event("A", 12, 0)
    said = {"last_extra_options": {}, "last_expert_flags": own}
    assert "NOT REPLACED: 12 of the 12 JXLs" in app.run([a], code=1, **said).stdout
    app.run([a], "--new-export-yes", 11, code=1, **said)
    assert not _aside_jxls(app.home)
    app.run([a], "--new-export-yes", 12, **said)
    assert len(_aside_jxls(app.home)) == 12
