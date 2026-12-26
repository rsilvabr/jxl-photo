"""Freeing space, the last step (gui/aside.py, gui/backed.py): originals that were set
aside are deleted for good.

    WHEN IT OPENS
    less than seven days since the last press into the folder; the journal can't say; a day to come   shut
    seven days                                                                                       all that is proven
                                                                                                     the backup is not read, and nothing is said of it
    before them, a backup that can be asked                              only photos whose every JXL is in it: each copy was read whole, just now
    no backup named, its drive away, busy, broken, of another version; on the photos' own disk under any
    name; on one that Windows doesn't tell (a share); a copy that can't be read                      "can't tell": opens nothing
    in the list but older, not copied, its copy gone, one bit another, never written                 "not in the backup"
    the library had another drive letter when it was copied                                          in it, by its bytes
    stopped while the copies are read                                                                no question
    the copy or the JXL is another by size or date since, gone, or on another disk now               nothing is deleted, look again
    THE QUESTION
    another number, none, a point in it, an older look, cancelled, the page left, pressed twice       nothing is deleted
    the day, the backup, the scripts' answer changed since the question                               nothing is deleted, look again
    the number goes to the scripts as it was typed                                                   "003" stays "003"
    WHAT BECAME OF IT, by the disk and the journal
    deleted (has its line); stayed, with why; whole in another place; untold: never "deleted"
    stopped, stopped now, the window killed at any line: the next one says the truth
    deleted before, by another window, by the menu: said so, and no warning; renamed in the folder, taken home: where it lies
    the drive goes in the middle: what the journal or the scripts' own lines said is counted, the rest can't be told;
        it comes back, under its letter or another, with other runs since: page and History are put right
    "no original was deleted" is said only when that is known of every photo
    one star given to the JXL; no JXL any more; changed in the folder                                stays, said in plain words
    THE FOLDER REFUSED AS A WHOLE   a JXL put in it, a list with a hole, an older format: nothing is asked

After each one: every photo is whole in one of its places, or has its line and its unchanged JXL.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")

import gui_aside_helper as h  # noqa: E402
from gui import aside, backed, engine, memory, parts, paths, server  # noqa: E402
from test_gui_aside_page import CUT, Lab, door, lab, place, slow, sums  # noqa: E402,F401
from test_gui_today import needs, until  # noqa: E402

DAY = 86400


def journal(folder):
    return [json.loads(x) for x in (Path(folder) / paths.ASIDE_JOURNAL).read_text("utf-8").splitlines() if x.strip()]


def age(folder, days):
    """The folder was made so many days ago."""
    f = Path(folder) / paths.ASIDE_JOURNAL
    when = datetime.datetime.fromtimestamp(time.time() - days * DAY).isoformat(timespec="seconds")
    f.write_text("".join(json.dumps(dict(e, when=when) if e["at"] == "start" else e, ensure_ascii=False) + "\n" for e in journal(folder)), "utf-8", newline="\n")


@pytest.fixture
def old(lab):
    """All nine photos were set aside eight days ago."""
    while True:
        assert lab.press(lab.look())["n"] == 9
        if len(lab.a.public()["folders"]) == 1:
            break
        lab.back()                                   # the minute changed between the two presets: two folders, and these tests want one
    lab.folder, lab.id = next((f["path"], f["id"]) for f in lab.a.folders if f["state"] == "here")
    age(lab.folder, 8)
    lab.a._look_around()
    lab.rel = os.path.relpath(lab.lib, lab.p.drive.top)
    return lab


def ask(lab, kind="tiff"):
    lab.ask(do="erase_look", folder=lab.id, kind=kind)
    lab.over()
    return lab.a.public()["erase"]


def go(lab, q, typed=None, wait=True):
    lab.ask(do="erase", look=q["id"], typed=str(q["n"]) if typed is None else typed)
    if wait:
        lab.over()
        return lab.a.public()["end"]


def gone(lab):
    """The photos that are nowhere, by content: each has its line, and its JXL is as it was."""
    held, home = sums(lab.folder), sums(lab.lib)
    out = {n for n, s in lab.before.items() if held.get(os.path.join(lab.rel, n)) != s and home.get(n) != s}
    said = {os.path.normcase(e["source"]) for e in journal(lab.folder) if e["at"] == "deleting"}
    assert {os.path.normcase(os.path.join(lab.rel, n)) for n in out} <= said
    assert sums(lab.lib, ".jxl") == lab.jxl
    return {os.path.basename(n) for n in out}


def refused(lab, key, **b):
    with pytest.raises(server.Problem) as e:
        lab.ask(**b)
    assert e.value.key == key, e.value.key
    assert not lab.a.busy


# --- the backup ----------------------------------------------------------------------------------

def catalog(dest, rows, version="3"):
    d = Path(dest) / backed.FOLDER
    d.mkdir(parents=True, exist_ok=True)
    (d / backed.LIST).unlink(missing_ok=True)
    c = sqlite3.connect(d / backed.LIST)
    c.execute("CREATE TABLE files (key TEXT PRIMARY KEY, rel TEXT NOT NULL, size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL, sha256 TEXT, source_path TEXT NOT NULL, copied_at TEXT, verified_at TEXT)")
    c.execute("CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT)")
    if version:
        c.execute("INSERT INTO meta VALUES ('schema_version', ?)", (version,))
    c.executemany("INSERT INTO files VALUES (?, ?, ?, ?, 'x', ?, ?, NULL)", [(rel.casefold(), rel, size, date, src, at) for rel, size, date, src, at in rows])
    c.commit()
    c.close()


def backup(dest, files, **change):
    """photo-backup has copied these files. change: {name: what is another way with it}."""
    rows = []
    for f in map(Path, files):
        rel, st, how = os.path.splitdrive(f)[1].strip("\\"), os.stat(f), change.get(f.stem, "")
        t = Path(dest) / rel
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_bytes(f.read_bytes()[:-1 if how == "cut" else None])
        if how == "lost":
            t.unlink()
        if how != "not there":
            rows.append((rel, st.st_size + (how == "size"), st.st_mtime_ns + (how == "date"), ("Q:" + str(f)[2:]) if how == "elsewhere" else str(f).upper(), None if how == "not copied" else "2026-12-20T10:14:00"))
    catalog(dest, rows)


@pytest.fixture
def apart(tmp_path, monkeypatch):
    """The backup, tmp_path / "b", lies on a disk of its own."""
    monkeypatch.setattr(backed, "disks", lambda p: frozenset({9 if backed.norm(p).startswith(backed.norm(tmp_path / "b")) else 1}))


def of(*files):
    return [(str(f), os.stat(f).st_size, os.stat(f).st_mtime_ns) for f in files]


def damage(f, how):
    """The copy is another one than it was, and its size is not."""
    s, raw = os.stat(f), bytearray(f.read_bytes())
    raw[:] = bytes(len(raw)) if how == "zeros" else raw
    raw[len(raw) // 2] ^= how == "bit"
    f.write_bytes(raw)
    os.utime(f, ns=(s.st_atime_ns, s.st_mtime_ns))


@pytest.mark.parametrize("how,want", [("", "yes"), ("size", "no"), ("date", "no"), ("elsewhere", "yes"), ("not there", "no"), ("not copied", "no"), ("lost", "no"), ("cut", "no"), ("bit", "no"), ("zeros", "no"), ("folder", "no")])
def test_what_counts_as_in_the_backup(tmp_path, apart, how, want):
    f, b = tmp_path / "写真 [x].jxl", tmp_path / "b"
    f.write_bytes(b"0123456789" * 700000)            # (more than is read at once)
    backup(b, [f], **{f.stem: how})
    copy = b / os.path.splitdrive(f)[1].strip("\\")
    if how in ("bit", "zeros"):
        damage(copy, how)
    if how == "folder":
        copy.unlink()
        copy.mkdir()
    r = backed.ask(str(b), of(f))
    assert r[:3] == ({str(f): want}, "", "2026-12-20T10:14:00" if want == "yes" else "") and list(r[3]) == [str(f)] * (want == "yes")


def test_two_entries_fit_and_one_is_proven(tmp_path, apart):
    """The library had another letter once, and was copied twice: the damaged copy first, then the good one last."""
    f, b = tmp_path / "a.jxl", tmp_path / "b"
    f.write_bytes(b"0123456789")
    for good in ("old", "new"):
        rows = []
        for n in ("old", "new"):
            (b / n).mkdir(parents=True, exist_ok=True)
            (b / n / "a.jxl").write_bytes(b"0123456789" if n == good else b"0123456780")
            rows.append((n + "\\a.jxl", 10, os.stat(f).st_mtime_ns, ("G:" if n == "old" else "D:") + str(f)[2:], "2026-12-2" + ("0" if n == "old" else "1")))
        catalog(b, rows)
        r = backed.ask(str(b), of(f))
        assert r[0] == {str(f): "yes"} and r[3][str(f)][0] == str(b / good / "a.jxl")
    # A place outside the backup is no copy of it.
    catalog(b, [("..\\a.jxl", 10, os.stat(f).st_mtime_ns, str(f), "2026-12-20")])
    assert backed.ask(str(b), of(f))[0] == {str(f): "no"}


def test_one_copy_cannot_be_read_and_the_others_can(tmp_path, apart, monkeypatch):
    f, b, real = [tmp_path / f"{n}.jxl" for n in "abc"], tmp_path / "b", backed._same
    for x in f:
        x.write_bytes(b"0123456789")
    backup(b, f)

    def same(p, *a):
        if p.endswith("b.jxl"):
            raise OSError(1117, "the device reported an error")
        return real(p, *a)
    monkeypatch.setattr(backed, "_same", same)
    r = backed.ask(str(b), of(*f))
    assert [r[0][str(x)] for x in f] == ["yes", "unknown", "yes"] and r[1] == "copy_unread" and len(r[3]) == 2

    def gone(p, *a):                                 # the drive goes in the middle: nothing is told of any
        if p.endswith("b.jxl"):
            os.rename(b, tmp_path / "away")
            raise FileNotFoundError(p)
        return real(p, *a)
    monkeypatch.setattr(backed, "_same", gone)
    r = backed.ask(str(b), of(*f))
    assert set(r[0].values()) == {"unknown"} and r[1] == "gone" and not r[3]


def test_it_is_told_how_far_it_is_and_it_can_be_stopped(tmp_path, apart):
    f, b, said = [tmp_path / f"{n}.jxl" for n in "abc"], tmp_path / "b", []
    for x in f:
        x.write_bytes(os.urandom(backed.PIECE * 2 + 5))
    size = backed.PIECE * 2 + 5
    backup(b, f, c="not there")
    damage(b / os.path.splitdrive(f[0])[1].strip("\\"), "bit")       # (one that is left early counts as done with)
    backed.ask(str(b), of(*f), lambda *a: said.append(a))
    assert said[0] == (0, 2 * size) and said[-1] == (2 * size, 2 * size) and [a for a, _ in said] == sorted(a for a, _ in said) and len(said) > 4
    said.clear()
    with pytest.raises(backed.Stopped):
        backed.ask(str(b), of(*f), lambda *a: said.append(a), lambda: len(said) > 3)
    assert len(said) == 4


def test_what_is_asked_again_at_the_press(tmp_path, apart, monkeypatch):
    f, b = tmp_path / "a.jxl", tmp_path / "b"
    f.write_bytes(b"0123456789")
    backup(b, [f])
    want, copy = of(f), b / os.path.splitdrive(f)[1].strip("\\")
    held = backed.ask(str(b), want)[3]
    good = lambda: backed.still(str(b), want, held) == {str(f)}
    assert good() and not backed.still(str(b), want, {}) and not backed.still("", want, held)
    s = os.stat(copy)
    for x in (copy, f):                              # another date; another size; not there
        d = os.stat(x)
        os.utime(x, ns=(d.st_atime_ns, d.st_mtime_ns + 10**9))
        assert not good()
        x.write_bytes(b"01234567890")
        os.utime(x, ns=(d.st_atime_ns, d.st_mtime_ns))
        assert not good()
        x.unlink()
        assert not good()
        x.write_bytes(b"0123456789")
        os.utime(x, ns=(d.st_atime_ns, d.st_mtime_ns))
        assert good()
    assert os.stat(copy).st_mtime_ns == s.st_mtime_ns
    monkeypatch.setattr(backed, "disks", lambda p: frozenset({1}))
    assert not good()
    monkeypatch.setattr(backed, "disks", lambda p: frozenset())
    assert not good()


# --- on which disk, as Windows says

def test_the_same_disk_under_any_name(tmp_path):
    """A junction, a `subst` letter and a share of this computer lead to the photos' own disk: none is a backup."""
    f, b = tmp_path / "top" / "a.jxl", tmp_path / "b"
    f.parent.mkdir()
    f.write_bytes(b"0123456789")
    here = backed.disks(str(tmp_path))
    if not here:
        pytest.skip("Windows does not say on which disk the tests are")
    backup(b, [f])
    j = tmp_path / "j"
    assert subprocess.run(["cmd", "/c", "mklink", "/J", str(j), str(b)], capture_output=True).returncode == 0
    try:
        with h.drive(b) as d, h.drive(f.parent) as e:
            for photo in (f, e.top / "a.jxl"):
                backup(b, [photo])
                for name in (b, j, d.top):
                    r = backed.ask(str(name), of(photo))
                    assert (r[0], r[1], r[3]) == ({str(photo): "unknown"}, "same_disk", {}), (photo, name)
    finally:
        os.rmdir(j)
    share = "\\\\localhost\\" + str(b).replace(":", "$", 1)
    if os.path.isdir(share):                         # its list is read (SQLite takes no server's name in an address), but which disk it is nobody says
        backed._open(share).close()
        assert backed.problem(share) == "which_disk" and backed.ask(share, of(f))[:2] == ({str(f): "unknown"}, "which_disk")


def test_a_folder_that_leads_to_another_disk(tmp_path):
    """And the other way round: a backup that is really on another one, also through a junction beside the photos."""
    temp = Path.home() / "AppData" / "Local" / "Temp"      # (not by LOCALAPPDATA: that is another one for the tests)
    if not temp.is_dir() or backed.between(backed.disks(str(temp)), backed.disks(str(tmp_path))):
        pytest.skip("needs two disks")
    f = tmp_path / "a.jxl"
    f.write_bytes(b"0123456789")
    b, j = Path(tempfile.mkdtemp(prefix="jxlgui_backup_", dir=temp)), tmp_path / "j"
    try:
        backup(b, [f])
        assert backed.ask(str(b), of(f))[0] == {str(f): "yes"}
        assert subprocess.run(["cmd", "/c", "mklink", "/J", str(j), str(b)], capture_output=True).returncode == 0
        assert backed.ask(str(j), of(f))[0] == {str(f): "yes"}
        k = b / "back"                               # and one folder of that backup leads home again
        assert subprocess.run(["cmd", "/c", "mklink", "/J", str(k), str(tmp_path)], capture_output=True).returncode == 0
        catalog(b, [("back\\a.jxl", *of(f)[0][1:], str(f), "2026-12-20")])
        assert backed.ask(str(b), of(f))[:2] == ({str(f): "unknown"}, "same_disk")
        os.rmdir(k)
        os.rmdir(j)
    finally:
        assert b.name.startswith("jxlgui_backup_")
        shutil.rmtree(b)


def test_the_address_of_a_list():
    assert backed.uri(r"\\NAS\fotos 1\a#b\c%d.sqlite") == backed.uri(r"\\?\UNC\NAS\fotos 1\a#b\c%d.sqlite") == "file:////NAS/fotos%201/a%23b/c%25d.sqlite?mode=ro"
    assert backed.uri(r"C:\x?y\é.sqlite") == "file:///C:/x%3Fy/%C3%A9.sqlite?mode=ro"


def test_what_cannot_be_told_is_never_a_no(tmp_path, monkeypatch):
    f, b = tmp_path / "a.jxl", tmp_path / "b"
    f.write_bytes(b"0123456789")
    st = os.stat(f)
    want = [(str(f), st.st_size, st.st_mtime_ns)]
    backup(b, [f])
    what = lambda folder: (lambda r: (r[0][str(f)], r[1]))(backed.ask(str(folder), want))
    assert what(b) == ("unknown", "same_disk")       # one disk: no backup
    monkeypatch.setattr(backed, "disks", lambda p: frozenset())
    assert what(b) == ("unknown", "which_disk")      # nobody says which: neither
    monkeypatch.setattr(backed, "disks", lambda p: frozenset({9}) if "b" in Path(p).parts else frozenset())
    assert what(b) == ("unknown", "which_disk")      # nor when it is the photos' own that is not told
    monkeypatch.setattr(backed, "disks", lambda p: frozenset({9, 8} if "b" in Path(p).parts else {1, 8}))
    assert what(b) == ("unknown", "same_disk")       # a volume over two disks, one of them the photos'
    monkeypatch.setattr(backed, "disks", lambda p: frozenset({9 if "b" in Path(p).parts else 1}))
    assert what(b) == ("yes", "")
    assert what("") == ("unknown", "none") and what(tmp_path / "x") == ("unknown", "gone")
    free = next(x for x in "QPONMLKJ" if not os.path.exists(x + ":\\"))
    assert what(free + ":\\b") == ("unknown", "away")
    j = b / backed.FOLDER / (backed.LIST + "-journal")
    j.write_bytes(b"x")
    assert what(b) == ("unknown", "unread")
    j.unlink()
    with sqlite3.connect(b / backed.FOLDER / backed.LIST) as c:      # it is being written
        c.execute("BEGIN EXCLUSIVE")
        assert what(b) == ("unknown", "unread")
    c.close()
    for v in ("4", None):
        catalog(b, [], v)
        assert what(b) == ("unknown", "unread")
    (b / backed.FOLDER / backed.LIST).write_bytes(b"no list at all" * 100)
    assert what(b) == ("unknown", "unread")


def test_it_is_only_read(tmp_path, apart):
    f, b = tmp_path / "a.jxl", tmp_path / "b"
    f.write_bytes(b"0123456789")
    backup(b, [f])
    before = {str(x): (x.stat().st_mtime_ns, x.read_bytes()) for x in b.rglob("*") if x.is_file()}
    assert backed.ask(str(b), [(str(f), 10, os.stat(f).st_mtime_ns)])[0][str(f)] == "yes"
    assert before == {str(x): (x.stat().st_mtime_ns, x.read_bytes()) for x in b.rglob("*") if x.is_file()}


PB = ROOT.parent / "photo-backup" / "selective_backup.py"


@pytest.mark.skipif(not PB.is_file(), reason="needs photo-backup beside this repository")
def test_the_real_photo_backup(tmp_path, apart):
    lib, b, pb = tmp_path / "lib", tmp_path / "b", tmp_path / "pb"
    pb.mkdir()                                       # (a copy of it: it keeps its logs beside itself)
    for f in [*PB.parent.glob("*.py"), PB.parent / "backup_modes.csv"]:
        shutil.copy2(f, pb)
    files = [lib / "Kyoto" / "_EXPORT" / "16B_JXL" / f"{n}.jxl" for n in ("a", "b", "写真")]
    files[0].parent.mkdir(parents=True)
    for f in files:
        f.write_bytes(b"\xff\x0a" + f.name.encode() * 50)
        (lib / "Kyoto" / f"{f.stem}.NEF").write_bytes(b"raw" + f.name.encode())
    r = subprocess.run([sys.executable, str(pb / PB.name), "--source", str(lib), "--dest", str(b), "--yes"], capture_output=True, stdin=subprocess.DEVNULL, env=dict(os.environ, PYTHONUTF8="1"))
    if r.returncode or not list(b.rglob("a.jxl")):
        pytest.skip(f"photo-backup copied nothing here: {r.stdout[-300:]}")
    st = lambda f: (str(f), os.stat(f).st_size, os.stat(f).st_mtime_ns)
    want = [st(f) for f in files]
    assert set(backed.ask(str(b), want)[0].values()) == {"yes"} and backed.ask(str(b), want)[2]
    os.utime(files[0])
    assert backed.ask(str(b), [st(f) for f in files])[0] == {str(files[0]): "no", str(files[1]): "yes", str(files[2]): "yes"}


def test_every_page_of_a_scan_has_to_be_there(tmp_path, apart, monkeypatch):
    f = [tmp_path / n for n in ("scan.jxl", "scan_page2.jxl")]
    for x in f:
        x.write_bytes(b"0123456789")
    x = object.__new__(aside.Erase)
    x.folder, x.backup, x.held = {"path": str(tmp_path)}, str(tmp_path / "b"), {}
    x.photos = [{"rel": "scan.tif", "why": "", "jxls": [(str(j), 10, os.stat(j).st_mtime_ns) for j in f]}]
    monkeypatch.setattr(aside, "opens", lambda folder: None)
    for there, n in (([f[0]], 0), ([f[1]], 0), (f, 1), ([], 0)):
        backup(tmp_path / "b", there)
        x.judge()
        assert len(x.go) == n and (x.said["yes"], x.said["no"], x.said["unknown"]) == ((1, 0, 0) if n else (0, 1, 0)) and x.stands()
    backup(tmp_path / "b", f)
    x.judge()
    next((tmp_path / "b").rglob("scan_page2.jxl")).unlink()
    assert not x.stands()


def test_the_folder_somebody_picks(tmp_path):
    catalog(tmp_path / "b", [])
    assert backed.home(str(tmp_path / "b")) == backed.home(str(tmp_path / "b" / backed.FOLDER)) == str(tmp_path / "b")
    assert backed.home(str(tmp_path)) == backed.home("") == ""


# --- when it opens ----------------------------------------------------------------------------------

@needs
def test_before_the_seven_days_nothing_can_be_deleted(old):
    f = Path(old.folder) / paths.ASIDE_JOURNAL
    whole = f.read_text("utf-8")
    for days in (0, 6.99, -1, -400):
        age(old.folder, days)
        refused(old, "aside.not_yet", do="erase_look", folder=old.id, kind="tiff")
    f.write_text(re.sub(r'"when": "[^"]*"', '"when": "some day"', whole), "utf-8")
    refused(old, "aside.not_yet", do="erase_look", folder=old.id, kind="tiff")
    # Two presses into one folder: the last one counts.
    f.write_text(whole + json.dumps(dict(journal(old.folder)[0], at="start", when=datetime.datetime.now().isoformat(timespec="seconds"))) + "\n", "utf-8")
    refused(old, "aside.not_yet", do="erase_look", folder=old.id, kind="tiff")
    f.write_text(whole, "utf-8")
    q = ask(old)
    assert q["n"] == 6 and q["backup"]["over"] and q["backup"]["why"] == "none"
    age(old.folder, 6)                               # (somebody put the clock back since the question)
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="6")
    assert not gone(old)


@needs
def test_before_that_day_only_what_is_in_the_backup(old, apart, tmp_path):
    age(old.folder, 1)
    jxls = sorted(old.lib.rglob("*.jxl"))
    b = tmp_path / "b"
    backup(b, jxls, p20240="date", p20241="elsewhere", p20250="elsewhere")
    damage(next(b.rglob("p20241.jxl")), "bit")       # as big and as old as it was
    old.a.set_backup(str(b))
    q = ask(old)
    assert (q["n"], q["waits"], q["stay"]) == (4, 2, 0) and {k: q["backup"][k] for k in ("yes", "no", "unknown", "over", "last")} == {"yes": 4, "no": 2, "unknown": 0, "over": False, "last": "2026-12-20T10:14:00"} and q["backup"]["asked"]
    refused(old, "aside.wrong_number", do="erase", look=q["id"], typed="6")
    e = go(old, q, "4")
    assert (e["n"], e["stay"]) == (4, 0) and gone(old) == {"p20242.tif", "p20250.tif", "p20251.tif", "p20252.tif"}
    assert len(json.loads((paths.aside_dir() / f"press-{q['id']}-0.json").read_text("utf-8"))["photos"]) == 4
    age(old.folder, 8)
    q = ask(old)                                     # and the others when it has come
    assert (q["n"], q["waits"], q["deleted"], q["untold"]) == (2, 0, 4, 0) and (q["backup"]["asked"], q["backup"]["why"], q["backup"]["yes"], q["backup"]["unknown"]) == (False, "", 0, 2)      # nothing was read, and nothing is said
    old.ask(do="erase_look", folder=old.id, kind="tiff", check=True)
    old.over()
    q = old.a.public()["erase"]
    assert q["n"] == 2 and q["backup"]["asked"] and (q["backup"]["yes"], q["backup"]["no"]) == (0, 2)


@needs
def test_the_copies_are_read_in_the_look_and_that_can_be_stopped(old, apart, tmp_path, monkeypatch):
    age(old.folder, 1)
    b, real, seen, wait = tmp_path / "b", backed._same, [], threading.Event()
    backup(b, sorted(old.lib.rglob("*.jxl")))
    old.a.set_backup(str(b))

    def slowly(*a):
        r = real(*a)
        if len(seen) == 2:
            wait.wait(60)
        seen.append(old.a.public()["job"])
        return r
    monkeypatch.setattr(backed, "_same", slowly)
    old.ask(do="erase_look", folder=old.id, kind="tiff")
    until(lambda: len(seen) == 2, 120)
    j = old.a.public()["job"]
    assert j["looks"] and 0 < j["backup"]["read"] < j["backup"]["size"] and abs(j["x"] - j["backup"]["read"] / j["backup"]["size"]) < 1e-9 and j["backup"]["day"] > time.time()
    old.ask(do="stop")
    wait.set()
    old.over()
    assert old.a.public()["erase"] is None and old.a.public()["end"] is None and len(seen) in (2, 3) and not gone(old)
    assert ask(old)["n"] == 6
    # A question whose day has come meanwhile: the backup may go, nobody needs it any more.
    age(old.folder, 8)
    shutil.rmtree(b)
    e = go(old, old.a.public()["erase"])
    assert e["n"] == 6


@needs
@pytest.mark.parametrize("why", ["same_disk", "which_disk", "gone", "unread"])
def test_a_backup_that_cannot_be_asked_opens_nothing(old, tmp_path, monkeypatch, why):
    b = tmp_path / "b"
    backup(b, sorted(old.lib.rglob("*.jxl")))
    old.a.set_backup(str(b))
    monkeypatch.setattr(backed, "disks", lambda p: frozenset({1} if why == "same_disk" else {9 if "b" in Path(p).parts else 1} if why != "which_disk" else {}))
    if why == "gone":
        shutil.rmtree(b)
    if why == "unread":
        (b / backed.FOLDER / backed.LIST).write_bytes(b"x" * 999)
    age(old.folder, 1)
    if why == "same_disk":                           # it can be asked, but it is none
        assert ask(old)["n"] == 0
    else:
        refused(old, "aside.not_yet", do="erase_look", folder=old.id, kind="tiff")
    age(old.folder, 8)
    q = ask(old)
    assert q["n"] == 6 and q["backup"]["why"] == why and (q["backup"]["yes"], q["backup"]["no"], q["backup"]["unknown"]) == (0, 0, 6)


@needs
def test_the_backup_goes_between_the_question_and_the_press(old, apart, tmp_path):
    b = tmp_path / "b"
    backup(b, sorted(old.lib.rglob("*.jxl")))
    old.a.set_backup(str(b))
    age(old.folder, 1)
    q = ask(old)
    assert q["n"] == 6
    os.rename(b, tmp_path / "away")
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="6")
    os.rename(tmp_path / "away", b)
    q = ask(old)
    copy = next(b.rglob("p20251.jxl"))
    os.utime(copy)                                   # somebody wrote to one copy since it was read
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="6")
    q = ask(old)
    copy.write_bytes(copy.read_bytes()[:-1])
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="6")
    assert ask(old)["n"] == 5
    q = ask(old)
    old.a.set_backup("")                             # another choice: the question is forgotten
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="6")
    assert not gone(old)


@needs
def test_picking_the_backup(old, tmp_path, monkeypatch):
    picked = [""]
    monkeypatch.setattr(old.app.shell, "pick_folder", lambda t: picked[0], raising=False)
    old.ask(do="backup")
    assert old.app.settings["backup"] == ""
    picked[0] = str(tmp_path)
    refused(old, "aside.no_backup", do="backup")
    catalog(tmp_path / "b", [])
    picked[0] = str(tmp_path / "b" / backed.FOLDER)
    old.ask(do="backup", folder="C:\\x")
    assert old.app.settings["backup"] == str(tmp_path / "b") == json.loads(paths.settings_file().read_text("utf-8"))["backup"]
    old.over()
    assert old.a.public()["backup"] == {"folder": str(tmp_path / "b"), "why": ""}
    old.ask(do="no_backup")
    assert old.app.settings["backup"] == ""


# --- the question ---------------------------------------------------------------------------------------

@needs
def test_only_the_number_that_was_typed(old, monkeypatch):
    q = ask(old)
    started = []
    monkeypatch.setattr(engine, "Child", lambda cmd, **k: started.append(cmd))
    for typed, key in ((None, "digits"), (6, "digits"), (6.0, "digits"), (True, "digits"), ("", "digits"), (" 6", "digits"), ("6.0", "digits"), ("+6", "digits"), ("６", "digits"), ("sim", "digits"), ("1.190", "digits"), ("0" * 9 + "6", "digits"), (["6"], "digits"),
                       ("5", "wrong_number"), ("7", "wrong_number"), ("0", "wrong_number"), ("66", "wrong_number")):
        refused(old, "aside." + key, do="erase", look=q["id"], typed=typed)
    for look in (q["id"] - 1, str(q["id"]), None, True, 1, float(q["id"]), old.folder, old.id):
        refused(old, "aside.old_look", do="erase", look=look, typed="6")
    assert not started and old.a.erase.id == q["id"]
    old.ask(do="erase_no")
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="6")
    assert old.a.public()["erase"] is None and not gone(old)


@needs
def test_the_number_goes_to_the_scripts_as_it_was_typed(old, monkeypatch):
    real, seen = engine.aside_cmd, []
    monkeypatch.setattr(engine, "aside_cmd", lambda *a, **k: seen.append(real(*a, **k)) or seen[-1])
    q = ask(old)
    e = go(old, q, "006")
    assert seen[-1][-2:] == ["--photos", "006"] and seen[-1][2:4] == ["--set-aside-delete", old.folder]
    assert (e["do"], e["n"], e["stay"], e["untold"], e["missing"], e["unknown"], e["why_not"]) == ("erase", 6, 0, 0, 0, 0, "") and e["kinds"] == {"tiff": 6}
    assert len(gone(old)) == 6
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="006")
    assert [(f["state"], f["n"], f["kinds"]) for f in old.a.folders if f["state"] != "empty"] == [("here", 3, {"jpeg": 3})]
    r = memory.public()["runs"][0]
    assert (r["kind"], r["do"], r["n"], r["size"]) == ("aside", "erase", 6, e["size"]) and not memory.public()["wait"]
    assert (paths.aside_dir() / f"receipt-{old.id}.jsonl").read_bytes() == (Path(old.folder) / paths.ASIDE_JOURNAL).read_bytes()
    # The JPEGs are a question of their own.
    q = ask(old, "jpeg")
    assert (q["n"], q["stay"], q["lossy"], q["kind"], q["deleted"]) == (3, 0, 0, "jpeg", 6)
    assert go(old, q)["n"] == 3 and len(gone(old)) == 9
    assert not old.a.public()["folders"]
    # The way back has nothing left to bring, and sync finds nothing to make.
    refused(old, "aside.not_here", do="back", folders=[old.id])


@needs
@pytest.mark.parametrize("by_hand", [False, True])
def test_a_new_scan_under_the_name_of_one_that_was_deleted(old, by_hand):
    """A scanner counts from the first number again: the JXL of that name is the only copy of the first one. Also where the
    dated folder was deleted in Explorer: the window has a copy of its journal, and the scripts read it."""
    q = ask(old)
    assert go(old, q)["n"] == 6
    if by_hand:
        shutil.rmtree(Path(old.folder).parent)
    d = old.lib / "2024" / "Kyoto [x]" / "_EXPORT" / "TIFF16"
    newer, older, same = h._tif(d / "p20240.tif", 77, days=-0.01), h._tif(d / "p20241.tif", 78, days=30), h._tif(d / "p20242.tif", 0, pixels=(h._pixels(26) * .9).astype("uint16"), days=-0.01)
    t, steps = old.app.today, old.kit / "today_steps.json"
    steps.write_text(json.dumps({"schema": 1, "steps": [{"preset": "MASTERS"}]}), "utf-8")
    old.app.call("today", {})
    until(lambda: not t.reading)
    old.app.call("look", {"names": ["MASTERS"]})                    # (it says so before anything is made)
    until(lambda: not t.busy, 300)
    named = {("p20240.tif", "why.only_copy"), ("p20241.tif", "why.only_copy"), ("p20242.tif", "why.only_copy")}       # (the last one: the same photo, darker)
    assert {(os.path.basename(i["file"]), i.get("key")) for i in t.results["MASTERS"]["items"]} == named
    p, = [p for p in t.public()["presets"] if p["name"] == "MASTERS"]
    old.app.call("routine", {"steps": {"MASTERS": p["of"]}, "switches": {"MASTERS": p["switches"]}, "sure": {"MASTERS": p["most"]["n"]} if p["most"] else {}, "held": ["MASTERS"] if p["theirs"] else []})
    until(lambda: not t.busy, 300)
    steps.unlink()
    now = sums(old.lib, ".jxl")
    assert now == old.jxl
    items = memory.runs()[-1]["items"]
    assert {(i["name"], i["key"]) for i in items} == named
    assert newer.exists() and older.exists() and same.exists()


@needs
def test_what_the_page_may_send_for_it(old):
    for b in ({"folder": old.id, "kind": "png"}, {"folder": old.id, "kind": None}, {"folder": old.folder, "kind": "tiff"}, {"folder": 99, "kind": "tiff"}, {"folder": True, "kind": "tiff"}, {"folder": None, "kind": "tiff"}):
        refused(old, "aside.no_folder", do="erase_look", **b)
    q = ask(old)
    assert q["lossy"] == 6 and q["refused"] is None and not gone(old)
    # A look to delete is none to set aside.
    refused(old, "aside.old_look", do="set", look=q["id"], n=6, of=[])
    old.look(MASTERS=[0])                            # and a look to set aside ends the question
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="6")


@needs
def test_an_answer_somebody_wrote_into(old):
    q = ask(old)
    f = Path(old.a.erase.file)
    f.write_text(f.read_text("utf-8") + " ", "utf-8")
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="6")
    assert old.a.erase is None and not gone(old)


# --- what stays, and why ------------------------------------------------------------------------------------

@needs
def test_a_star_a_lost_jxl_a_changed_photo_and_one_that_is_open(old):
    j = {f.stem: f for f in old.lib.rglob("*.jxl")}
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-XMP-xmp:Rating=5", "-@", "-"], input=("-charset\nfilename=utf8\n" + str(j["p20240"]) + "\n").encode(), check=True)
    j["p20241"].unlink()
    d = Path(old.folder) / old.rel
    changed = next(d.rglob("p20242.tif"))
    changed.write_bytes(changed.read_bytes() + b"x")
    (Path(old.folder) / "note.txt").write_text("mine", "utf-8")
    old.jxl = sums(old.lib, ".jxl")
    old.before = {n: s for n, s in old.before.items() if "p20242" not in n}
    q = ask(old)
    assert q["n"] == 3 and dict(map(tuple, q["why"])) == {"data_differs": 1, "jxl_gone": 1, "changed_in_folder": 1, "unknown_file": 1}
    assert {p["name"]: p["why"] for p in old.ask(do="names", which="kept")["photos"]}["p20240.tif"] == "data_differs"
    with open(next(d.rglob("p20250.tif")), "rb"):
        e = go(old, q)
    assert (e["n"], e["why_stay"], e["stay"]) == (2, [["open_elsewhere", 1]], 1) and gone(old) == {"p20251.tif", "p20252.tif"} and changed.exists()
    assert memory.items(memory.public()["runs"][0]["id"])[0]["key"] == "aside.why.open_elsewhere"


def test_no_word_tells_anybody_to_delete_by_hand():
    """The scripts say so of a JXL whose data differ, and nobody may read it as "harmless"."""
    words = parts.words()
    assert not [k for k, w in words.items() if k.startswith("aside.") and re.search(r"by hand|in Explorer|à mão|no Explorer|harmless|inofensiv", w["en"] + w["pt"]) and k != "aside.state.gone"]
    for w in words["aside.why.data_differs"].values():
        assert "delete" not in w and "apag" not in w


def test_every_word_of_the_scripts_has_ours():
    import jxl_photo_common as c
    words = parts.words()
    assert aside.ERASE_KIND == c.ASIDE_ERASE_KIND and {Path(s).name: k for k, s in aside.SCRIPTS.items()} == {n: k for n, (k, _) in c._ASIDE_ERASE_AS.items()}
    assert not {k for k in {*c.ASIDE_WHY, "elsewhere", "untold", "not_reached", "rejected", "still_there"} if f"aside.why.{k}" not in words}
    text = (ROOT / "jxl_photo_common.py").read_text("utf-8")
    text = text[text.index("def _aside_erasable("):text.index("def _aside_erase_photos(")]
    no = set(re.findall(r'\bno\("([a-z_]+)"', text))
    assert len(no) >= 10 and not {k for k in {*no, "not_judged"} if f"aside.no.{k}" not in words}


@needs
@pytest.mark.parametrize("how,why", [("a jxl in it", "merged"), ("a hole in the list", "journal_damaged"), ("a later version", "newer"), ("older jxls", "not_originals")])
def test_a_folder_that_is_refused_as_a_whole(old, how, why):
    f = Path(old.folder) / paths.ASIDE_JOURNAL
    raw = f.read_bytes()
    if how == "a jxl in it":
        (Path(old.folder) / "x.jxl").write_bytes(b"x")
    elif how == "a hole in the list":
        f.write_bytes(raw + b"\0" * 40 + b"\n")
    elif how == "a later version":
        f.write_bytes(raw.replace(b'"format": 1', b'"format": 2'))
    else:
        f.write_bytes(raw.replace(b'"originals"', b'"older_jxls"'))
    q = ask(old)
    assert q["refused"]["why"] == why and q["n"] == 0 and q["stay"] == 0
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="0")
    refused(old, "aside.old_look", do="erase", look=q["id"], typed="6")
    assert len(old.whole()) == 9


@needs
def test_a_look_that_gives_no_answer(old, monkeypatch):
    monkeypatch.setattr(aside, "read_erase", lambda f: (_ for _ in ()).throw(aside.Bad("x")))
    assert ask(old) is None and old.a.public()["end"]["why"] == "erase_look" and not gone(old)


@needs
def test_an_answer_of_another_folder(old, monkeypatch):
    real = aside.read_erase
    monkeypatch.setattr(aside, "read_erase", lambda f: dict(real(f), folder=old.folder + " 2"))
    assert ask(old) is None and old.a.public()["end"]["why"] == "erase_look"


# --- stopped, killed, untold ----------------------------------------------------------------------------------

@needs
def test_untold_is_said_and_never_called_deleted(old):
    """The line is there, the end is not, and the photo is nowhere: as after a kill in that very moment, or a hand."""
    going = [e for e in journal(old.folder) if e["at"] == "going" and e["source"].endswith(".tif")]
    f = Path(old.folder) / paths.ASIDE_JOURNAL
    at = f.stat().st_size

    def begun(e):
        with open(f, "a", encoding="utf-8") as t:
            t.write(json.dumps({**e, "at": "deleting"}, ensure_ascii=False) + "\n")
    begun(going[0])                                  # nowhere
    os.unlink(Path(old.folder) / going[0]["source"])
    begun(going[1])                                  # taken home by hand, whole
    os.rename(Path(old.folder) / going[1]["source"], old.p.drive.top / going[1]["source"])
    begun(going[2])                                  # still in the folder
    os.makedirs((Path(old.folder).parent / "2026-01-01 10-00" / going[3]["source"]).parent)
    os.rename(Path(old.folder) / going[3]["source"], Path(old.folder).parent / "2026-01-01 10-00" / going[3]["source"])
    begun(going[3])                                  # moved into another dated folder by hand
    os.unlink(Path(old.folder) / going[4]["source"])     # nowhere, and this run never came to it
    q = ask(old)
    assert (q["n"], q["deleted"], q["untold"]) == (2, 0, 1)
    photos = [{"src": str(old.p.drive.top / e["source"]), "rel": e["source"], "size": e["size"], "kind": "tiff", "date": e["mtime_ns"], "folder": old.folder, "base": str(old.p.drive.top), "why": "", "words": ""} for e in going[:5]]
    ledger = aside.Ledger("erase", [old.folder], {old.folder: at})
    ledger.read()
    r = aside.tell("erase", aside.outcome("erase", photos, ledger))
    assert (r["n"], r["untold"], r["stay"], r["why_stay"], r["missing"], r["elsewhere"], r["head"]) == (0, 1, 1, [["not_reached", 1]], 1, 2, "erase_unsure")
    assert r["places"] == sorted([str(Path(old.folder).parent / "2026-01-01 10-00"), os.path.dirname(photos[1]["src"])])
    r = aside.tell("erase", aside.outcome("erase", photos, ledger, there=False))
    assert r["unknown"] == 5 and r["head"] == "erase_unsure"


@needs
@pytest.mark.parametrize("line,n", [("delete_begin", 1), ("deleting", 1), ("deleted", 1), ("deleting", 3)])
def test_stop_now_in_a_delete(old, monkeypatch, line, n):
    q = ask(old)
    go(old, q, wait=False)
    slow(monkeypatch, old, (line, n))
    old.ask(do="stop_now")
    old.over()
    e, lost = old.a.public()["end"], gone(old)
    done = {os.path.basename(x["source"]) for x in journal(old.folder) if x["at"] == "deleted"}
    assert e["n"] == len(done) and e["n"] + e["untold"] == len(lost) and e["n"] + e["untold"] + e["stay"] == 6 and not e["missing"]
    q = ask(old)
    assert q["n"] == 6 - len(lost) and q["deleted"] == len(done) and q["untold"] == len(lost) - len(done)


@needs
def test_stop_finishes_the_photo_in_hand(old):
    q = ask(old)
    go(old, q, wait=False)
    until(lambda: old.a.job is None or old.a.job.child, 60)
    old.ask(do="stop")
    old.over()
    e = old.a.public()["end"]
    assert e["stopped"] and e["n"] == len(gone(old)) and e["n"] + e["stay"] == 6 and not e["untold"]


CUT_ERASE = CUT.replace('a.call("aside", {"do": "back", "folders": [f["id"] for f in a.aside.folders if f["state"] == "here"]})', '''
    f = next(f for f in a.aside.folders if f["state"] == "here")
    assert f["path"].upper().startswith(%(drive)r)
    a.call("aside", {"do": "erase_look", "folder": f["id"], "kind": "tiff"})
    while a.aside.busy: time.sleep(.02)
    a.call("aside", {"do": "erase", "look": a.aside.erase.id, "typed": "6"})''')


@needs
@pytest.mark.parametrize("line,n", [("delete_begin", 1), ("deleting", 1), ("deleted", 1), ("deleting", 2), ("deleted", 3), ("deleting", 5), ("delete_end", 1)])
def test_a_window_killed_in_a_delete_is_told_by_the_next(old, line, n):
    old.app.close()
    p = subprocess.Popen([sys.executable, "-c", CUT_ERASE % {"tests": str(ROOT / "tests"), "root": str(ROOT), "do": "erase", "drive": old.p.drive.name}], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    f = Path(old.folder) / paths.ASIDE_JOURNAL
    try:
        assert p.stdout.readline().strip() == "begun", p.stdout.read()
        until(lambda: f.read_bytes().count(b'{"at": "' + line.encode() + b'"') >= n)
    finally:
        p.kill()
        p.wait()
    time.sleep(0.3)
    lost = gone(old)
    done = {os.path.basename(x["source"]) for x in aside.journal(f.read_bytes().split(b"\n")) if x["at"] == "deleted"}
    old.app = old.window()
    old.ask()
    old.over()
    cut = next((x["cut"] for x in old.a.public()["folders"] if x["cut"]), None)
    if cut is None:                                  # it had come to its end, and written that down
        assert memory.public()["runs"][0]["n"] == 6 == len(lost)
        return
    assert (cut["do"], cut["of"], cut["n"], cut["untold"], cut["stay"], cut["missing"], cut["unknown"]) == ("erase", 6, len(done), len(lost - done), 6 - len(lost), 0, 0)
    assert len([w for w in memory.public()["wait"] if w["key"] == "aside.why.untold"]) == len(lost - done)
    q = ask(old)
    assert (q["n"], q["deleted"], q["untold"]) == (6 - len(lost), len(done), len(lost - done))
    if q["n"]:
        assert go(old, q)["n"] == q["n"]
    assert old.back()["n"] == 3 and len(old.whole(gone={n for n in old.before if n.endswith(".tif")})) == 0


@needs
def test_a_part_is_put_back_after_a_part_was_deleted(old, tmp_path, apart):
    age(old.folder, 1)
    backup(tmp_path / "b", sorted((old.lib / "2024").rglob("*.jxl")))
    old.a.set_backup(str(tmp_path / "b"))
    assert go(old, ask(old))["n"] == 3
    e = old.back()
    assert (e["n"], e["stay"], e["missing"]) == (6, 0, 0) and gone(old) == {"p20240.tif", "p20241.tif", "p20242.tif"}


# --- what an end says --------------------------------------------------------------------------------------------

def past(old):
    """The last line of History, and what waits there."""
    p = memory.public()
    r = p["runs"][0]
    return r, sorted(w["key"] for w in p["wait"])


def same(e, r):
    """The page and History say the same, by the same words."""
    assert all(e[k] == r[k] for k in ("do", "head", "says", "n", "size", "stay", "before", "elsewhere", "missing", "unknown", "untold")), (e, r)
    assert e["n"] + sum(n for _, n in e["says"]) == e["of"]


def test_what_an_end_begins_with():
    """"None" is said of an end only when that is known of every photo."""
    f = lambda do="erase", **n: aside.tell(do, [{"is": k, "size": 1, "kind": "tiff", "why": "stopped", "place": "x"} for k, m in n.items() for _ in range(m)])
    for do in ("set", "back", "erase"):
        assert f(do, went=1, unknown=5)["head"] == do and f(do, stayed=3)["head"] == do + "0" and f(do, stayed=3, elsewhere=1, already=1)["head"] == do + "0"
        for k in ("untold", "unknown", "missing"):
            assert f(do, stayed=3, **{k: 1})["head"] == do + "_unsure"
        assert f(do)["head"] == do + "_unsure"       # which photos they were is not known any more
    assert f(before=2, stayed=1)["head"] == "erase_before" and f(before=2, untold=1)["head"] == "erase_unsure"
    r = f(went=2, before=1, stayed=1, elsewhere=1, untold=1, unknown=1, missing=1)
    assert r["n"] == 2 and dict(map(tuple, r["says"])) == dict.fromkeys(("before", "stay", "elsewhere", "untold", "unknown", "missing"), 1)
    words = parts.words()
    for do in ("set", "back", "erase"):
        for tail in ("", "0", "_unsure", *(["_before"] if do == "erase" else [])):
            assert all(f"aside.{x}.{do}{tail}" in words for x in ("end", "cut", "hist"))


class Pull:
    """The test's own drive goes in Windows, and comes back."""

    def __init__(self, old):
        self.name, self.top = old.p.drive.name, str(old.top)

    def out(self):
        assert os.path.samefile(self.name + "\\", self.top)
        with h.alone():
            assert subprocess.run(["subst", self.name, "/D"], capture_output=True).returncode == 0

    def back(self):
        end = time.time() + 60
        while time.time() < end:
            with h.alone():
                if not os.path.exists(self.name + "\\"):
                    subprocess.run(["subst", self.name, self.top], capture_output=True)
            if os.path.samefile(self.name + "\\", self.top):
                return
            time.sleep(1)                            # (another worker has the letter just now)
        raise AssertionError(self.name)


def on_disk(old):
    """The folder and its journal, by the way that is there without the letter."""
    f = old.top / os.path.relpath(old.folder, old.p.drive.top)
    return f, f / paths.ASIDE_JOURNAL


@needs
@pytest.mark.parametrize("then", ["nothing", "deleted by the menu", "put back by the menu", "asked at once"])
def test_the_drive_is_pulled_in_a_delete_and_comes_back(old, monkeypatch, tmp_path, then):
    """What was known when it went is said, the rest can't be told; and when it is back page and History are right."""
    q, (f, j), pull = ask(old), on_disk(old), Pull(old)
    real, held = aside.Job.run, []

    def run(job, cmd, folder, logs, each, name):     # it goes as soon as two are deleted, before the window reads that line
        def line(s):
            if name == "erase" and not held and j.read_bytes().count(b'{"at": "deleted"') >= 2:
                held.append(1)
                pull.out()
            each(s)
        return real(job, cmd, folder, logs, line, name)
    monkeypatch.setattr(aside.Job, "run", run)
    try:
        e = go(old, q)
        assert held
        there = {x.name for x in f.rglob("*.tif")}
        lines = {os.path.basename(x["source"]) for x in aside.journal(j.read_bytes().split(b"\n")) if x["at"] == "deleted"}
        assert 0 < e["n"] <= 6 - len(there) and e["unknown"] == 6 - e["n"] and not e["untold"] and not e["missing"]
        r, wait = past(old)
        same(e, r)
        assert not wait and old.a.public()["later"]
        old.ask()                                    # still away: nothing new is said
        old.over()
        assert past(old)[0] == r
    finally:
        pull.back()
    if then == "deleted by the menu":                # what others did since is not this run's
        look = tmp_path / "l.json"
        for more in (["--set-aside-look", str(look)], ["--only", str(look), "--photos", str(len(there))]):
            assert not there or subprocess.run([sys.executable, str(old.kit / engine.ENCODER), "--set-aside-delete", old.folder, *more], env=h.env(tmp_path), capture_output=True, stdin=subprocess.DEVNULL).returncode == 0
    elif then == "put back by the menu":
        subprocess.run([sys.executable, str(old.kit / engine.ENCODER), "--set-aside-back", old.folder], env=h.env(tmp_path), capture_output=True, stdin=subprocess.DEVNULL)
    n = len(memory.public()["runs"])
    if then == "asked at once":                      # nobody opened the page: the next piece of work reads it first
        old.a._look_around()
        ask(old)
    else:
        old.ask()
    old.over()
    now, wait = past(old)
    assert len(memory.public()["runs"]) == n and now["id"] == r["id"] and not old.a.public()["later"] and not list(paths.aside_dir().glob("later-*"))
    more = {"deleted by the menu": "before", "put back by the menu": "elsewhere"}.get(then, "stay")
    assert now["n"] == len(lines) and now["unknown"] == 0 and now["untold"] == 6 - len(there) - len(lines) and (not there or now[more] == len(there))
    if then != "asked at once":
        same(old.a.public()["end"], now)
        assert len(wait) == now["untold"]


@needs
def test_what_was_heard_before_the_drive_went_is_enough(old, monkeypatch):
    """The lines of the journal; and where it can't be read any more, those of the scripts themselves."""
    q, real = ask(old), aside.Aside._there
    monkeypatch.setattr(old.a, "_there", lambda *a: False)
    e = go(old, q)
    assert e["n"] == 6 and not e["unknown"] and not old.a.public()["later"]
    monkeypatch.setattr(old.a, "_there", lambda *a: real(old.a, *a))
    old.a._look_around()
    q = ask(old, "jpeg")
    monkeypatch.setattr(old.a, "_there", lambda *a: False)
    monkeypatch.setattr(aside.Ledger, "read", lambda self: [])
    e = go(old, q)
    assert e["n"] == 3 and e["head"] == "erase" and not e["unknown"] and len(gone(old)) == 9


@needs
def test_nothing_was_heard_and_the_letter_is_another_one_then(old, monkeypatch):
    q, real = ask(old), aside.Aside._there
    monkeypatch.setattr(old.a, "_there", lambda *a: False)
    with monkeypatch.context() as m:
        m.setattr(aside.Ledger, "read", lambda self: [])
        m.setattr(aside.Ledger, "hear", lambda *a: None)
        e = go(old, q)
    assert (e["n"], e["unknown"], e["head"]) == (0, 6, "erase_unsure") and past(old)[0]["head"] == "erase_unsure"
    pull, other = Pull(old), h.Drive(old.top)
    try:
        h.only_there(monkeypatch, old.p.drive, other)
        pull.out()
        monkeypatch.setattr(old.a, "_there", lambda *a: real(old.a, *a))
        old.a.offered = [{"rows": [{"src": str(other.top / "Fotos 写真"), "why": ""}]}]
        old.a._look_around()
        old.a._put_right()
        r, wait = past(old)
        assert (r["n"], r["unknown"], r["head"]) == (6, 0, "erase") and not wait
        same(old.a.public()["end"], r)
    finally:
        other.away()
        pull.back()


@needs
def test_a_drive_that_lost_its_last_writes(old, monkeypatch):
    """The scripts said "deleted", the drive went, and when it is back the photo lies there: it was not deleted."""
    q, real = ask(old), aside.Aside._there
    held = {f: f.read_bytes() for f in (Path(old.folder) / old.rel).rglob("p20240.tif")}
    f, date = next(iter(held)), os.stat(next(iter(held)))
    monkeypatch.setattr(old.a, "_there", lambda p: False)
    with monkeypatch.context() as m:                 # of two of them nothing was heard, so there is something to put right
        m.setattr(aside.Ledger, "read", lambda self: [])
        hear = aside.Ledger.hear
        m.setattr(aside.Ledger, "hear", lambda self, line, folder: None if "p20251" in line or "p20252" in line else hear(self, line, folder))
        e = go(old, q)
    assert (e["n"], e["unknown"]) == (4, 2)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(held[f])
    os.utime(f, ns=(date.st_atime_ns, date.st_mtime_ns))
    monkeypatch.setattr(old.a, "_there", lambda *a: real(old.a, *a))
    old.ask()
    old.over()
    r = past(old)[0]
    assert (r["n"], r["stay"], r["unknown"]) == (5, 1, 0) and memory.items(r["id"])[0]["key"] == "aside.why.still_there"


@needs
def test_history_was_cleared_before_the_drive_came_back(old, monkeypatch):
    q, real = ask(old), aside.Aside._there
    monkeypatch.setattr(old.a, "_there", lambda *a: False)
    monkeypatch.setattr(aside.Ledger, "hear", lambda *a: None)
    with monkeypatch.context() as m:
        m.setattr(aside.Ledger, "read", lambda self: [])
        assert go(old, q)["unknown"] == 6
    memory.clear()
    monkeypatch.setattr(old.a, "_there", lambda *a: real(old.a, *a))
    old.ask()
    old.over()
    assert not memory.public()["runs"] and not old.a.public()["later"] and old.a.public()["end"]["n"] == 6


@needs
def test_stopped_before_anything_began(old):
    q = ask(old)
    real = aside.Job.run

    def run(job, *a):
        job.stop(now=True)
        return real(job, *a)
    aside.Job.run = run
    try:
        e = go(old, q)
    finally:
        aside.Job.run = real
    same(e, past(old)[0])
    assert (e["head"], e["stay"], e["stopped"]) == ("erase0", 6, True) and not gone(old)


@needs
@pytest.mark.parametrize("who", ["window", "menu"])
def test_deleted_by_another_since_the_question(old, tmp_path, who):
    """They are deleted for good, and nobody has to look for them."""
    q = ask(old)
    if who == "window":
        b = old.window()
        try:
            b.call("aside", {"do": "state"})
            old.over(b)
            b.call("aside", {"do": "erase_look", "folder": old.id, "kind": "tiff"})
            old.over(b)
            b.call("aside", {"do": "erase", "look": b.aside.erase.id, "typed": "6"})
            old.over(b)
        finally:
            b.close()
    else:
        look = tmp_path / "l.json"
        for more in (["--set-aside-look", str(look)], ["--only", str(look), "--photos", "6"]):
            assert subprocess.run([sys.executable, str(old.kit / engine.ENCODER), "--set-aside-delete", old.folder, *more], env=h.env(tmp_path), capture_output=True, stdin=subprocess.DEVNULL).returncode == 0
    assert len(gone(old)) == 6
    e = go(old, q)
    r, wait = past(old)
    same(e, r)
    assert (e["n"], e["before"], e["missing"], e["head"]) == (0, 6, 0, "erase_before") and not wait


@needs
def test_another_run_is_at_it_and_its_lines_are_not_ours(old, monkeypatch):
    q, real, f = ask(old), engine.Child, Path(old.folder) / paths.ASIDE_JOURNAL
    e = [x for x in journal(old.folder) if x["at"] == "going" and x["source"].endswith(".tif")][0]
    says = "11:00:00 | ERROR | Nothing was deleted: another run is setting originals aside, putting them back or deleting them, in X."

    def child(cmd, **k):
        if "--photos" not in cmd:
            return real(cmd, **k)
        with open(f, "a", encoding="utf-8") as t:
            t.write(json.dumps({"at": "delete_begin"}) + "\n" + json.dumps({**e, "at": "deleting"}, ensure_ascii=False) + "\n" + json.dumps({"at": "deleted", "source": e["source"]}, ensure_ascii=False) + "\n")
        os.unlink(Path(old.folder) / e["source"])
        return real([sys.executable, "-c", f"import sys; print({says!r}); sys.exit(2)"], **k)
    monkeypatch.setattr(engine, "Child", child)
    r = go(old, q)
    assert (r["n"], r["before"], r["stay"], r["why_not"], r["head"]) == (0, 1, 5, "busy", "erase_before")


@needs
def test_renamed_or_taken_home_since_the_question(old):
    """Whole under another name in the folder; whole at home; and one nobody finds."""
    q = ask(old)
    d = {x.name: x for x in (Path(old.folder) / old.rel).rglob("*.tif")}
    d["p20240.tif"].rename(d["p20240.tif"].with_name("a new name.tif"))
    home = old.lib / Path(d["p20241.tif"]).relative_to(Path(old.folder) / old.rel)
    os.rename(d["p20241.tif"], home)
    d["p20242.tif"].unlink()
    e = go(old, q)
    r, wait = past(old)
    same(e, r)
    assert (e["n"], e["elsewhere"], e["missing"], e["stay"], e["before"]) == (3, 2, 1, 0, 0) and wait == ["aside.why.nowhere"]
    assert e["places"] == sorted([str(d["p20240.tif"].with_name("a new name.tif")), str(home.parent)])


def test_another_photo_as_big_and_as_old_is_not_taken_for_it(tmp_path):
    day = tmp_path / paths.ASIDE / "2026-01-01 10-00"
    day.mkdir(parents=True)
    (day / "x.tif").write_bytes(b"0123456789")
    os.utime(day / "x.tif", ns=(5 * 10**9, 5 * 10**9))
    p, sha = {"rel": "a.tif", "size": 10, "date": 5 * 10**9}, lambda b: hashlib.sha256(b).hexdigest()
    lying = lambda: aside._Lying([str(day)])
    assert lying().find(p, "a.tif", sha(b"0123456789")) == str(day / "x.tif")
    assert lying().find(p, "a.tif", sha(b"9876543210")) == "" and lying().find(p, "a.tif", "") == ""


@needs
def test_a_kill_and_then_others_in_the_folder(old):
    """The window was killed, and before the next one opened the menu put the rest back: "back" is no "deleted"."""
    going = [x for x in journal(old.folder) if x["at"] == "going" and x["source"].endswith(".tif")]
    f = Path(old.folder) / paths.ASIDE_JOURNAL
    at = f.stat().st_size
    w = lambda *l: open(f, "a", encoding="utf-8").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in l))
    w({"at": "delete_begin"}, {**going[0], "at": "deleting"}, {"at": "deleted", "source": going[0]["source"]})
    os.unlink(Path(old.folder) / going[0]["source"])
    os.rename(Path(old.folder) / going[1]["source"], old.p.drive.top / going[1]["source"])
    w({"at": "back", "source": going[1]["source"]}, {"at": "delete_begin"}, {**going[2], "at": "deleting"}, {"at": "deleted", "source": going[2]["source"]})
    os.unlink(Path(old.folder) / going[2]["source"])
    photos = [{"src": str(old.p.drive.top / x["source"]), "rel": x["source"], "size": x["size"], "kind": "tiff", "date": x["mtime_ns"], "folder": old.folder, "base": str(old.p.drive.top), "why": "", "words": ""} for x in going[:4]]
    ledger = aside.Ledger("erase", [old.folder], {old.folder: at})
    ledger.read()
    r = aside.tell("erase", aside.outcome("erase", photos, ledger))
    assert (r["n"], r["elsewhere"], r["before"], r["stay"], r["head"]) == (1, 1, 1, 1, "erase")


@needs
def test_the_scripts_refuse_the_press(old, monkeypatch):
    """Whatever the window thinks: another number on the list than was typed ends with 2, and nothing is deleted."""
    q = ask(old)
    real = aside.write_list

    def one_less(id_, n, d):
        return real(id_, n, dict(d, photos=d["photos"][1:]))
    monkeypatch.setattr(aside, "write_list", one_less)
    e = go(old, q)
    assert (e["n"], e["stay"], e["why_not"]) == (0, 6, "error") and "6 was typed" in e["said"] and not gone(old)


@needs
def test_closing_asks_in_a_delete_too(old):
    go(old, ask(old), wait=False)
    old.app.clients.append(types.SimpleNamespace(put=lambda ev: None))
    assert old.a.writes is old.a.busy and old.app.may_close() is not old.a.writes
    old.app.clients.clear()
    old.app.close()
    e = old.a.end
    assert e["n"] == len(gone(old)) and e["n"] + e["stay"] == 6


# --- the door ----------------------------------------------------------------------------------------------------

def test_the_two_shapes_and_no_other(door):  # noqa: F811
    py, enc, day = paths.python_exe(), os.path.join(door.kit, engine.ENCODER), door.day
    out = str(paths.aside_dir() / "look-12-0.json")
    for s in (engine.ENCODER, engine.TRANSCODER):
        x = os.path.join(door.kit, s)
        assert engine.aside_cmd(door.kit, "erase_look", day, script=s, out=out) == [py, x, "--set-aside-delete", day, "--set-aside-look", out]
        assert engine.aside_cmd(door.kit, "erase", day, script=s, out=door.list, typed="12") == [py, x, "--set-aside-delete", day, "--only", door.list, "--photos", "12"]
    w, top = "--set-aside-delete", os.path.dirname(day)
    bad = [[w, day], [w, day, "--only", door.list], [w, day, "--photos", "12"], [w, day, "--only", door.list, "--photos", ""], [w, day, "--only", door.list, "--photos", "x"], [w, day, "--only", door.list, "--photos", "+1"], [w, day, "--only", door.list, "--photos", "１"],
           [w, day, "--only", door.list, "--photos", "1" * 10], [w, day, "--only", out, "--photos", "12"], [w, day, "--photos", "12", "--only", door.list], [w, top, "--only", door.list, "--photos", "12"], [w, day + "\\.", "--only", door.list, "--photos", "12"],
           [w, day, "--only", door.list, "--photos", "12", "--delete-source"], [w, day, "--set-aside-look", door.list], [w, day, "--set-aside-look", str(door.tmp / "look-12-0.json")], ["--set-aside", door.list, "--photos", "12"], [w + "=" + day, "--only", door.list, "--photos", "12"], [w, door.kit, "--set-aside-look", out]]
    for c in bad:
        with pytest.raises(engine.Refused):
            engine.check_aside([py, enc, *c])
    for n in ("jxl_photo.py", "jxl_tiff_decoder.py", "jxl_recompressor.py"):
        with pytest.raises(engine.Refused):
            engine.check_aside([py, os.path.join(door.kit, n), w, day, "--only", door.list, "--photos", "12"])


@needs
def test_nothing_deletes_until_the_number_is_there(old, monkeypatch):
    """The page comes and goes, looks, is cancelled, sets aside and puts back: no command that deletes."""
    real, seen = subprocess.Popen, []

    class Spy(real):
        def __init__(self, cmd, *a, **k):
            seen.append(cmd if isinstance(cmd, list) else [cmd])
            super().__init__(cmd, *a, **k)
    monkeypatch.setattr(engine.subprocess, "Popen", Spy)
    old.ask()
    old.over()
    ask(old)
    old.ask(do="erase_no")
    old.back()
    old.press(old.look())
    assert any("--set-aside-delete" in c for c in seen) and not any("--only" in c or "--photos" in c or any(str(a).startswith("--delete") for a in c) for c in seen)
