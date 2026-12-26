"""3.0.0-dev4: the way back from 'jxl-photo set aside' asks the FOLDER what lies
in it. The journal only says where each file lay: whatever became of it (a list
pressed twice, a line cut, another folder's, a later version's, none at all), a
photo that lies there comes back or is NAMED, with its place, and "0 stayed" is
said of a folder that holds none (B1, B2 of the check of 3.0.0-dev3).

The photos are JPEGs, packed and set aside by the real scripts, once; every
test gets the folder as that press left it, at the same path. `_back` holds the
rule for every row, whatever else the row asks.
"""
import json
import os
import random
import re
import shutil
import stat
import subprocess
import sys
import types
from pathlib import Path

import pytest

import test_v300_k3_set_aside as S
from test_v300_k3_set_aside import (ASIDE, ENC, JOURNAL, TRA, _env, _folder, _jpg,
                                    _journal, _look, _main, _run, _sums, windows)

pytestmark = S.pytestmark
ARGS = ["--mode", "3", "--force-transcode", "--effort", "1", "--workers", "2", "--sync"]
ALL = {"p0", "p1", "p2", "p3"}


@pytest.fixture(scope="module")
def pressed(tmp_path_factory):
    home = tmp_path_factory.mktemp("back, 旅")
    lib = home / "lib"
    for i in range(4):
        _jpg(lib / "a [x]" / f"p{i}.jpg", i + 1)
    _run(home, TRA, lib, *ARGS)
    shutil.copytree(lib, home / "whole")
    out, d = _look(home, TRA, lib, *ARGS)
    _run(home, TRA, "--set-aside", out)
    shutil.copytree(lib, home / "left")
    shutil.copytree(home / ASIDE, home / "went")
    return types.SimpleNamespace(home=home, lib=lib, out=out, folder=_folder(d))


@pytest.fixture
def x(pressed, monkeypatch):
    """The state right after the press."""
    for d in ("lib", ASIDE, "elsewhere"):
        shutil.rmtree(pressed.home / d, ignore_errors=True)
    shutil.copytree(pressed.home / "left", pressed.lib)
    shutil.copytree(pressed.home / "went", pressed.home / ASIDE)
    for k, v in _env(pressed.home).items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("OneDrive", raising=False)
    return types.SimpleNamespace(**vars(pressed), photos=pressed.lib / "a [x]",
                                 j=pressed.folder / JOURNAL,
                                 held=pressed.folder / "lib" / "a [x]",
                                 whole=pressed.home / "whole" / "a [x]")


def _lying(folder):
    return sorted(f for f in Path(folder).rglob("*") if f.is_file() and f.name != JOURNAL
                  and not f.name.startswith("checksums.md5"))


def _says(folder, before, out, code):
    """The rule, for any run of the way back: what lies in the folder now is
    named, with its place, and counted; what came back is the file that lay there."""
    now = _lying(folder)
    for f in now:
        assert re.search(r"STAYS IN THE FOLDER.*\| " + re.escape(str(f)), out), (f.name, out[-3000:])
    assert f"| {len(now)} stayed in" in out, out[-1500:]
    if now:
        assert code != 0
    assert "Traceback" not in out
    lost = [f for f in before if f not in now and not any(
        g.read_bytes() == before[f] for g in folder.parent.parent.rglob("*") if g.is_file())]
    assert not lost


def _back(x, back, code, folder=None, script=TRA):
    folder = Path(folder or x.folder)
    before = {f: f.read_bytes() for f in _lying(folder)}
    r = _run(x.home, script, "--set-aside-back", folder, code=None)
    _says(folder, before, r.stdout, r.returncode)
    there = {f.stem for f in x.photos.glob("*.jpg")} if x.photos.exists() else set()
    assert (there, r.returncode) == (set(back), code), r.stdout[-3000:]
    return r.stdout


def _lines(x):
    return x.j.read_bytes().splitlines(keepends=True)


def _write(x, lines):
    x.j.write_bytes(b"".join(lines))


# --- the journal in every state -------------------------------------------------------

def _without(*words):
    def change(x):
        _write(x, [b if not any(w in b for w in words) or b"p1.jpg" not in b else b[:20] + b"\n"
                   for b in _lines(x)])
    return change


def _tail(x):
    b = _lines(x)
    _write(x, [*b[:len(b) // 2], b[len(b) // 2][:30]])


def _zeros(x):
    b = x.j.read_bytes()
    x.j.write_bytes(b[:len(b) // 2] + bytes(len(b) - len(b) // 2))


def _shuffled(x):
    b = _lines(x)
    random.Random(5).shuffle(b)
    _write(x, b)


def _text(old, new):
    return lambda x: x.j.write_text(x.j.read_text("utf-8").replace(old, new), "utf-8")


def _another_folders(x):
    _text("p0.jpg", "q0.jpg")(x)
    _text("p1.jpg", "q1.jpg")(x)


JOURNALS = {
    # what happened to it: (change, the photos that come back, exit)
    "as it was": (lambda x: None, ALL, 0),
    "one line cut": (_without(b'"going"'), ALL, 0),             # its second line knows the place
    "both lines cut": (_without(b'"going"', b'"done"'), ALL - {"p1"}, 1),
    "its end cut": (_tail, None, 1),
    "its end zeros": (_zeros, None, 1),
    "no first line": (lambda x: _write(x, _lines(x)[1:]), set(), 1),
    "empty": (lambda x: x.j.write_bytes(b""), set(), 1),
    "gone": (lambda x: x.j.unlink(), set(), 1),
    "doubled": (lambda x: _write(x, _lines(x) * 2), ALL, 0),
    "shuffled": (_shuffled, ALL, 0),
    "upside down": (lambda x: _write(x, _lines(x)[::-1]), ALL, 0),
    "saved as UTF-16": (lambda x: x.j.write_text(x.j.read_text("utf-8"), "utf-16"), set(), 1),
    "saved with a BOM": (lambda x: x.j.write_text(x.j.read_text("utf-8"), "utf-8-sig"), ALL, 0),
    "a later version's fields": (_text('"source"', '"path"'), set(), 1),
    "a later version's number": (_text('"format": 1', '"format": 2'), ALL, 0),
    "a later version's words": (_text('"at": "going"', '"at": "leaves"'), ALL, 0),
    "without what it holds": (_text('"holds": "originals", ', ""), ALL, 0),
    "with what it does not hold": (_text('"originals"', '"older_jxls"'), ALL, 0),
    "another folder's": (_another_folders, {"p2", "p3"}, 1),
    "its paths lead out": (_text('"source": "lib', '"source": "..\\\\lib'), set(), 1),
    "a kept behind every photo": (lambda x: _write(x, _lines(x) + [json.dumps(
        {"at": "kept", "source": f"lib\\a [x]\\p{i}.jpg", "why": "gone"}).encode() + b"\n"
        for i in range(4)]), ALL, 0),
    "lines of nonsense": (lambda x: _write(x, _lines(x) + [json.dumps(e).encode() + b"\n" for e in (
        {"at": "going", "source": "a\x00b"}, {"at": "done", "source": 7}, {"at": "done"}, 5, [1],
        {"at": "going", "source": "C:x"}, {"at": "going", "source": ""}, {"at": ["going"]})]), ALL, 0),
    "said to be back": (lambda x: _write(x, _lines(x) + [json.dumps(
        {"at": "back", "source": f"lib\\a [x]\\p{i}.jpg"}).encode() + b"\n"
        for i in range(4)]), ALL, 0),
}


@pytest.mark.parametrize("name", JOURNALS)
def test_whatever_became_of_the_journal(x, name):
    change, back, code = JOURNALS[name]
    change(x)
    if back is None:                # how many lines are whole is not the point: some, not all
        folder = {f: f.read_bytes() for f in _lying(x.folder)}
        r = _run(x.home, TRA, "--set-aside-back", x.folder, code=code)
        _says(x.folder, folder, r.stdout, r.returncode)
        assert 0 < len(_lying(x.folder)) < 4
        return
    out = _back(x, back, code)
    for p in back:
        assert (x.photos / f"{p}.jpg").read_bytes() == (x.whole / f"{p}.jpg").read_bytes()
        assert os.stat(x.photos / f"{p}.jpg").st_mtime_ns == os.stat(x.whole / f"{p}.jpg").st_mtime_ns
    if back == ALL:
        assert [f.name for f in x.folder.iterdir()] == [JOURNAL]
        assert "STAYS" not in out and "NOT FOUND" not in out and "CHANGED" not in out
        assert "Put back: 0" in _back(x, ALL, 0)        # once more: nothing to do


@pytest.mark.parametrize("which", ["a", "b"])
def test_two_dated_folders_merged_in_explorer(x, which):
    """Only one of the two journals is left."""
    _text("p2.jpg", "q2.jpg")(x)
    _text("p3.jpg", "q3.jpg")(x)
    if which == "b":
        _text("p0.jpg", "p9.jpg")(x)
        _text("q2.jpg", "p2.jpg")(x)
    out = _back(x, {"p0", "p1"} if which == "a" else {"p1", "p2"}, 1)
    assert "no line of the journal says where it was" in out


# --- pressed twice -----------------------------------------------------------------------

def test_the_same_list_pressed_twice(x):
    r = _run(x.home, TRA, "--set-aside", x.out)         # nothing of the list stayed
    assert r.stdout.count("ALREADY THERE") == 4 and " STAYS " not in r.stdout
    assert "0 stayed | 4 were in that folder already" in r.stdout
    end = _journal(x.folder)[-1]
    assert (end["at"], end["away"], end["kept"], end["already"]) == ("end", 0, 0, 4)
    assert not [e for e in _journal(x.folder) if e["at"] == "kept"]
    assert [e["why"] for e in _journal(x.folder) if e["at"] == "already"] == ["in_aside_folder"] * 4
    _back(x, ALL, 0)


@windows
def test_two_were_open_then_the_same_list_again(x):
    _back(x, ALL, 0)
    shutil.rmtree(x.home / ASIDE)
    files = [open(x.photos / f"p{i}.jpg", "rb") for i in (2, 3)]
    _run(x.home, TRA, "--set-aside", x.out, code=1)
    for f in files:
        f.close()
    assert len(_lying(x.folder)) == 2
    with open(x.photos / "p3.jpg", "rb"):
        r = _run(x.home, TRA, "--set-aside", x.out, code=1)
    assert "Set aside: 1 original(s)" in r.stdout
    assert "1 stayed | 2 were in that folder already" in r.stdout
    _run(x.home, TRA, "--set-aside", x.out)
    assert len(_lying(x.folder)) == 4
    _back(x, ALL, 0)


def test_a_second_press_met_a_new_photo_at_the_old_place(x):
    """place_taken: the one that lies there already is not forgotten for it."""
    new = _jpg(x.photos / "p0.jpg", 9, days=0).read_bytes()
    (x.lib / "a [x]" / "converted_jxl" / "p0.jxl").unlink()
    _run(x.home, TRA, x.lib, *ARGS)
    out, d = _look(x.home, TRA, x.lib, *ARGS, name="look2.json")
    d["runs"][0]["folder"] = str(x.folder)                  # within the same minute
    out.write_text(json.dumps(d), "utf-8")
    r = _run(x.home, TRA, "--set-aside", out, code=1)
    assert "a file already lies at its place" in r.stdout
    said = _back(x, ALL, 1)
    assert "a file lies at its old place already" in said
    assert (x.photos / "p0.jpg").read_bytes() == new
    (x.photos / "p0.jpg").unlink()
    _back(x, ALL, 0)
    assert (x.photos / "p0.jpg").read_bytes() == (x.whole / "p0.jpg").read_bytes()


# --- the folder in every state --------------------------------------------------------------

def test_renamed_or_moved_inside_the_folder(x):
    (x.held / "p0.jpg").rename(x.held / "p0 x.jpg")
    (x.held / "p1.jpg").rename(x.folder / "p1.jpg")
    out = _back(x, {"p2", "p3"}, 1)
    assert out.count("NOT FOUND") == 2 and "2 not found" in out


def test_a_file_of_somebody_elses_is_named_and_what_windows_puts_there_is_not(x):
    (x.folder / "mine.txt").write_text("own", "utf-8")
    (x.held / "Thumbs.db").write_bytes(b"x")
    (x.folder / "desktop.ini").write_bytes(b"x")
    r = _run(x.home, ENC, "--set-aside-back", x.folder, code=1)
    assert "1 stayed" in r.stdout and str(x.folder / "mine.txt") in r.stdout
    assert "Thumbs" not in r.stdout and "desktop" not in r.stdout
    assert {f.stem for f in x.photos.glob("*.jpg")} == ALL


def test_deleted_in_the_folder(x):
    (x.held / "p1.jpg").unlink()
    (x.held / "p2.jpg").unlink()
    _jpg(x.photos / "p2.jpg", 9)                # exported again meanwhile: nothing is missing
    out = _back(x, ALL - {"p1"}, 1)
    assert re.findall(r"NOT FOUND.*\| (.*)", out) == [str(x.photos / "p1.jpg")]


def test_changed_in_the_folder_it_comes_back_and_is_said(x):
    st = os.stat(x.held / "p1.jpg")
    _jpg(x.held / "p1.jpg", 9)
    os.utime(x.held / "p2.jpg")                 # a new date alone is no change
    out = _back(x, ALL, 1)
    assert re.findall(r"CHANGED.*\| (.*)", out) == [str(x.photos / "p1.jpg")]
    assert "0 stayed" in out and "1 came back changed" in out and st.st_size


@windows
def test_a_link_inside_is_named_and_not_entered(x):
    other = x.home / "elsewhere"
    _jpg(other / "far.jpg", 9)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(x.held / "link"), str(other)], check=True,
                   capture_output=True)
    try:
        r = _run(x.home, TRA, "--set-aside-back", x.folder, code=1)
        assert str(x.held / "link") in r.stdout and "far.jpg" not in r.stdout
        assert "1 stayed" in r.stdout and (other / "far.jpg").exists()
    finally:
        os.rmdir(x.held / "link")


def test_a_folder_in_there_that_cannot_be_opened_is_named(x, monkeypatch):
    import jxl_jpeg_transcoder as t
    said, real = [], os.scandir

    def scandir(p="."):
        if str(p).endswith("a [x]") and ASIDE in str(p):
            raise PermissionError(13, "made up", str(p))
        return real(p)
    monkeypatch.setattr(os, "scandir", scandir)
    for n in ("info", "warning", "error"):
        monkeypatch.setattr(t.logger, n, lambda m, *a, **k: said.append(str(m)))
    _main(t, "--set-aside-back", x.folder, code=1)
    assert [m for m in said if "STAYS" in m and str(x.held) in m and "made up" in m]
    assert all((x.held / f"p{i}.jpg").exists() for i in range(4))
    assert not [m for m in said if "0 stayed" in m] and [m for m in said if "0 and what could" in m]


@pytest.mark.parametrize("how", ["moved", "another disk"])
def test_refused_as_a_whole_every_photo_is_named(x, how):
    folder = x.folder
    if how == "moved":
        folder = x.home / "elsewhere" / ASIDE / folder.name
        folder.parent.mkdir(parents=True)
        shutil.move(x.folder, folder)
    else:
        lines = _journal(x.folder)
        lines[0]["volume"] ^= 0x1234
        x.j.write_text("".join(json.dumps(e) + "\n" for e in lines), "utf-8")
    out = _back(x, set(), 2, folder)
    assert out.count("STAYS") == 4 and str(x.home) in out.splitlines()[-2]


def test_not_a_folder_of_photos_set_aside(x):
    for folder, words in ((x.home / ASIDE, "one of the dated folders"), (x.lib, "is no folder of"),
                          (x.home / "nowhere", "No such folder")):
        r = _run(x.home, TRA, "--set-aside-back", folder, code=2)
        assert words in r.stdout and "stayed" not in r.stdout
    empty = x.home / ASIDE / "2020-01-01 00-00"         # killed before its first line
    empty.mkdir()
    r = _run(x.home, TRA, "--set-aside-back", empty)
    assert "0 stayed" in r.stdout


def test_a_photo_that_never_came_in_lies_in_a_later_folder(x):
    """Killed between "going" and the rename, then pressed in another minute."""
    later = x.folder.with_name("2030-01-01 00-00")
    shutil.copytree(x.folder, later)
    shutil.rmtree(x.folder / "lib")
    _write(x, [b for b in _lines(x) if b'"going"' in b or b'"start"' in b])
    r = _run(x.home, TRA, "--set-aside-back", x.folder)
    assert "STAYS" not in r.stdout and r.stdout.count("NOT IN THIS FOLDER") == 4
    assert "NOT FOUND" not in r.stdout and str(later) in r.stdout
    _back(x, ALL, 0, later)


# --- what goes wrong on the way ----------------------------------------------------------------

@windows
def test_a_journal_that_cannot_be_written_keeps_nothing_back(x):
    os.chmod(x.j, stat.S_IREAD)
    try:
        assert "The journal cannot be written" in _back(x, ALL, 0)
    finally:
        os.chmod(x.j, stat.S_IREAD | stat.S_IWRITE)


def test_a_journal_that_fails_on_the_way_keeps_nothing_back(x, monkeypatch):
    import jxl_jpeg_transcoder as t

    def no(*a, **k):
        raise OSError(28, "made up")
    monkeypatch.setattr(t._common._AsideJournal, "write", no)
    _main(t, "--set-aside-back", x.folder)
    assert _sums(x.photos, ".jpg") == _sums(x.whole, ".jpg")


def test_a_photo_that_cannot_be_read_stays_alone(x, monkeypatch, capsys):
    import jxl_jpeg_transcoder as t
    os.utime(x.held / "p1.jpg")         # so its bytes are asked
    real = t._common._aside_sha256

    def sha(held):
        if "p1" in str(held):
            raise OSError(23, "bad sector, made up")
        return real(held)
    monkeypatch.setattr(t._common, "_aside_sha256", sha)
    _main(t, "--set-aside-back", x.folder, code=1)
    assert [f.name for f in _lying(x.folder)] == ["p1.jpg"]
    assert "bad sector" in capsys.readouterr().out
    assert {f.stem for f in x.photos.glob("*.jpg")} == ALL - {"p1"}


def test_stopped_on_the_way_the_rest_is_named(x, monkeypatch, capsys):
    import jxl_jpeg_transcoder as t
    real = t._common._aside_one_back
    before = {f: f.read_bytes() for f in _lying(x.folder)}

    def one(g, *a):
        g._ctrl_c_seen = True
        return real(g, *a)
    monkeypatch.setattr(t._common, "_aside_one_back", one)
    _main(t, "--set-aside-back", x.folder, code=130)
    out = capsys.readouterr().out
    assert len(_lying(x.folder)) == 3 and out.count("the run was stopped before it") == 3
    _says(x.folder, before, out, 130)


@windows
def test_one_open_in_a_program_stays_and_the_next_time_comes(x):
    with open(x.held / "p1.jpg", "rb"):
        out = _back(x, ALL - {"p1"}, 1)
    assert "open in another program" in out
    _back(x, ALL, 0)


@pytest.mark.own_process
@pytest.mark.skipif(os.name != "nt", reason="os._exit in the held rename")
@pytest.mark.parametrize("n", [1, 2, 3])
def test_killed_on_the_way_the_next_one_ends_it(x, n):
    code = ("import sys, os; sys.path.insert(0, sys.argv.pop(1)); n = int(sys.argv.pop(1))\n"
            "import jxl_jpeg_transcoder as t\nc = t._common; real = c._HeldFile.rename_to; seen = []\n"
            "def f(self, to):\n    real(self, to); seen.append(to)\n"
            "    os._exit(9) if len(seen) == n else None\n"
            "c._HeldFile.rename_to = f; t.main()")
    r = subprocess.run([sys.executable, "-c", code, str(S.REPO), str(n), "--set-aside-back",
                        str(x.folder)], env=_env(x.home), capture_output=True,
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 9 and len(_lying(x.folder)) == 4 - n
    _back(x, ALL, 0)


# --- the words a photo stays with (m5) -----------------------------------------------------------

@pytest.mark.parametrize("gate, here", [
    ("round-trip verification FAILED on page 0: PSNR 21.4 dB < 32 dB | this output was not written "
     "by this run (SKIP); if it was archived at a different --distance, re-run with that distance "
     "or set VERIFY_ROUNDTRIP = False",
     "round-trip verification FAILED on page 0: PSNR 21.4 dB < 32 dB | this output was not written "
     "by this run (SKIP)"),
    ("provenance check failed: its existing output failed the provenance check — the markers do not "
     "prove that file is an archive of THIS photo as it is now (absent, unreadable, foreign, or the "
     "TIFF changed since that output was written); re-encode it with --overwrite, or run "
     "--provenance adopt with a folder-collapsing mode",
     "provenance check failed: its existing output failed the provenance check — the markers do not "
     "prove that file is an archive of THIS photo as it is now (absent, unreadable, foreign, or the "
     "TIFF changed since that output was written)"),
    ("pages were discarded (re-run with --multipage-mode split to encode every page)",
     "pages were discarded"),
    ("MASTER_MAX_DISTANCE 0.1 keeps it", ""), ("", ""), (None, "")])
def test_what_a_gate_advises_is_not_said_here(gate, here):
    import jxl_photo_common as com
    assert com._aside_finding(gate) == here


def test_no_advice_reaches_the_journal(x, monkeypatch):
    """The gate's words of a run that deletes, given to a press."""
    import jxl_photo_common as com
    g = types.SimpleNamespace(_g={"_ASIDE": {"stay": {}}}, _ASIDE={"stay": {}}, _ctrl_c_seen=False)
    monkeypatch.setattr(com, "_script_get", lambda g_, n, d=None: g._ASIDE)
    monkeypatch.setattr(com, "_interrupted", lambda g_: False)
    com._aside_note_stay(g, "a.tif", "it differs; pass --delete-skipped to delete it", com.NP_PIXELS)
    com._aside_note_stay(g, "b.tif", "run again with DELETE_SKIPPED = True", com.NP_PIXELS)
    assert list(g._ASIDE["stay"].values()) == [("not_proven", "it differs"), ("not_proven", "")]


# --- cloud folders in other languages (m4) --------------------------------------------------------

@pytest.mark.parametrize("name", [
    "My Drive", "Meu Drive", "O meu disco", "Meine Ablage", "Mi unidad", "Mon Drive", "Il mio Drive",
    "マイドライブ", "マイト\u3099ライフ\u3099", "Geteilte Ablagen", "Unidades compartidas",
    "Drive condivisi", "Drive partag\u00e9s", "共有ドライブ", "OneDrive - Personnel", "iCloudDrive"])
def test_a_cloud_folder_by_its_name_in_the_languages_at_hand(name, tmp_path):
    import jxl_photo_common as com
    assert com._in_cloud(tmp_path / name / "2024", roots=[])
    assert not com._in_cloud(tmp_path / (name + " 2024") / "x", roots=[]) or name.startswith("OneDrive")


