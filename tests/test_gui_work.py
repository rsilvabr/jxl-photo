"""Where the window puts what it needs only for a moment (gui/work.py): which
folder may serve, what is said when it can't, and that nothing is ever removed
that the window did not make.

What was tried for each state of a folder, when it is chosen / before each work:

    gone, its drive pulled out       work.gone      / the usual place, said once
    on the network                   work.network   / the same
    a stick or a card                work.stick     / the same
    full                             work.full      / first emptied, then the same
    may not be written to            work.readonly  / the same
    in a cloud folder                work.cloud     / (asked when it is chosen)
    has a %                          work.percent   / the usual place
    more than 100 characters         work.long      / the usual place
    photos in it, around it, or Sync's work.photos  / Sync's: the usual place
    Japanese, an emoji, spaces       serves
    a link                           what it leads to is asked
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from _kept_bytecode import copy_scripts  # noqa: E402
from gui import compare, convert, engine, library, parts, paths, server, shell, work  # noqa: E402

needs = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))) or os.name != "nt", reason="needs the tools")


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """A place of its own for each test, and no word of this computer's disks."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(work, "_held", {})
    monkeypatch.setattr(work, "_chosen", "")
    monkeypatch.setattr(work, "cloud_folders", lambda: [])
    monkeypatch.setattr(work, "free", lambda p: 500 * work.GB)
    # pytest's own folder has a long name; what counts is what is added to it.
    monkeypatch.setattr(work, "LONGEST", work.units(tmp_path) + 60)
    yield
    work.leave()


def photo(path, n=96):
    y, x = np.mgrid[0:n, 0:n * 4 // 3]
    path.parent.mkdir(parents=True, exist_ok=True)
    tifffile.imwrite(path, np.stack([x * 500 % 65535, y * 600 % 65535, (x + y) * 250 % 65535], -1).astype(np.uint16), photometric="rgb", software="Capture One")
    return path


def left_by(base, dead=True, name=None):
    """A window's folder as one that crashed left it (or one that is open)."""
    d = Path(base) / (name or "w4242-0123456789ab")
    (d / "compare").mkdir(parents=True)
    (d / "compare" / "02.jxl").write_bytes(b"x" * 1000)
    (d / work.MARK).write_text(work.SAYS, "utf-8")
    if dead:
        return d
    f = open(d / work.MARK, "r+b")
    work._lock(f)
    return d, f


# --- which folder may serve ----------------------------------------------------------------

@pytest.mark.parametrize("name", ["plain", "写真 が一時", "📷 a [b] (c) & d", "with space "[:-1] + "s"])
def test_a_folder_that_serves(tmp_path, name):
    d = tmp_path / name
    d.mkdir()
    assert work.check(str(d)) == ""
    assert not list(d.iterdir())                             # to ask leaves nothing behind
    assert work.settle(str(d)) == "" and work.folder().parent == d / work.NAME
    assert work.is_ours(work.folder()) and paths.child_env()["TEMP"].startswith(str(d))
    work.leave()
    assert not list(d.iterdir())


def test_a_folder_that_is_gone(tmp_path):
    assert work.check(str(tmp_path / "no")) == "work.gone"
    f = tmp_path / "file"
    f.write_text("x")
    assert work.check(str(f)) == "work.gone"


def test_not_a_percent_and_not_too_long(tmp_path, monkeypatch):
    p, long, fits = tmp_path / "50% done", tmp_path / ("l" * 70), tmp_path / ("l" * 59)
    for d in (p, long, fits):
        d.mkdir()
    assert [work.check(str(d)) for d in (p, long, fits)] == ["work.percent", "work.long", ""]
    monkeypatch.setattr(work, "LONGEST", work.units(tmp_path) + 1 + 8)
    e = tmp_path / "📷📷📷📷📷"                              # Windows counts two for each
    e.mkdir()
    assert len(str(e)) <= work.LONGEST and work.check(str(e)) == "work.long"


@pytest.mark.parametrize("kind,why", [(4, "work.network"), (2, "work.stick"), (3, ""), (6, "")])
def test_what_kind_of_drive(tmp_path, monkeypatch, kind, why):
    monkeypatch.setattr(work, "drive_type", lambda p: kind)
    assert work.check(str(tmp_path)) == work.check(str(tmp_path), now=True) == why


def test_a_share_is_the_network(tmp_path):
    assert work.drive_type(r"\\server\photos\x") == 4
    unc = "\\\\localhost\\" + str(tmp_path).replace(":", "$", 1)
    if os.path.isdir(unc):                                   # this computer's own share
        assert work.check(unc) == "work.network"


def test_a_cloud_folder(tmp_path, monkeypatch):
    c = tmp_path / "OneDrive"
    (c / "Desktop").mkdir(parents=True)
    (tmp_path / "OneDrive other").mkdir()
    monkeypatch.setattr(work, "cloud_folders", lambda: [str(c).upper()])
    assert work.check(str(c)) == work.check(str(c / "Desktop")) == "work.cloud"
    assert work.check(str(tmp_path / "OneDrive other")) == ""


def test_where_the_cloud_folders_are_said(tmp_path, monkeypatch):
    monkeypatch.undo()
    monkeypatch.setenv("OneDrive", str(tmp_path / "od"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    (tmp_path / "Dropbox").mkdir()
    (tmp_path / "Dropbox" / "info.json").write_text(json.dumps({"personal": {"path": str(tmp_path / "db")}, "x": 3}), "utf-8")
    assert {str(tmp_path / "od"), str(tmp_path / "db")} <= set(work.cloud_folders())


def test_not_where_photos_are(tmp_path):
    photo(tmp_path / "lib" / "2025" / "a.TIF")
    (tmp_path / "lib" / "2025" / "sub" / "deep").mkdir(parents=True)
    (tmp_path / "beside").mkdir()
    for d in ("lib/2025", "lib/2025/sub/deep"):
        assert work.check(str(tmp_path / d)) == "work.photos", d
    assert work.check(str(tmp_path / "beside")) == "" and work.check(str(tmp_path)) == ""       # photos somewhere below it are apart
    known = [str(tmp_path / "Beside").upper()]                # a folder Sync reads, empty today
    assert work.check(str(tmp_path / "beside"), known) == work.check(str(tmp_path / "beside"), known, now=True) == "work.photos"


def test_a_link_is_asked_for_what_it_leads_to(tmp_path):
    photo(tmp_path / "lib" / "a.tif")
    j = tmp_path / "link"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(j), str(tmp_path / "lib")], check=True, capture_output=True)
    assert work.check(str(j)) == "work.photos"
    (tmp_path / "lib" / "sub").mkdir()
    assert work.check(str(j / "sub"), [str(tmp_path / "lib")], now=True) == "work.photos"


def test_no_room_and_no_right_to_write(tmp_path, monkeypatch):
    monkeypatch.setattr(work, "free", lambda p: work.GB)
    assert work.check(str(tmp_path)) == "work.full" and work.check(str(tmp_path), now=True) == ""      # enough to go on, not to begin
    monkeypatch.setattr(work, "free", lambda p: 100 << 20)
    assert work.check(str(tmp_path), now=True) == "work.full"
    monkeypatch.setattr(work, "free", lambda p: 500 * work.GB)
    d = tmp_path / "locked"
    d.mkdir()
    me = os.environ["USERNAME"]
    subprocess.run(["icacls", str(d), "/deny", f"{me}:(W,AD,WD)"], check=True, capture_output=True)
    try:
        assert work.check(str(d)) == "work.readonly"
        assert work.settle(str(d)) == "work.readonly" and work.folder().parent == work.usual()
    finally:
        subprocess.run(["icacls", str(d), "/remove:d", me], check=True, capture_output=True)


# --- nothing is removed that the window did not make ------------------------------------------------

def test_what_a_crash_left_goes_and_nothing_else(tmp_path):
    d = tmp_path / "t"
    base = d / work.NAME
    gone = left_by(base)
    open_, f = left_by(base, dead=False, name="w77-aaaaaaaaaaaa")
    keep = [photo(base / "his photo.tif"), photo(left_by(base, name="w4242-0123456789ab photos") / "b.tif"),      # the mark in it, another name
            photo(base / "20190815" / "c.tif"),               # digits only, not in the program's own cache
            photo(base / "w1-0123456789ab" / "d.tif"),        # the very name, without the mark
            photo(d / "e.tif")]
    fake = base / "w2-0123456789ab"
    photo(fake / "f.tif")
    (fake / work.MARK).write_text("something else", "utf-8")
    (fake / "f.tif").stat()
    work.clean([str(d)])
    assert not gone.exists() and open_.exists() and (open_ / "compare" / "02.jxl").exists()
    assert all(k.exists() for k in keep) and (fake / "f.tif").exists()
    f.close()
    work.clean([str(d)])
    assert not open_.exists() and all(k.exists() for k in keep) and base.exists()


def test_a_link_in_there_loses_only_itself(tmp_path):
    p = photo(tmp_path / "lib" / "a.tif")
    d = left_by(tmp_path / "t" / work.NAME)
    for at in (d / "j", d / "compare" / "j"):
        subprocess.run(["cmd", "/c", "mklink", "/J", str(at), str(p.parent)], check=True, capture_output=True)
    work.clean([str(tmp_path / "t")])
    assert not d.exists() and p.exists() and not (tmp_path / "t" / work.NAME).exists()
    # and the whole folder as a link to somewhere else is not entered
    real = left_by(tmp_path / "elsewhere")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(tmp_path / "t" / work.NAME), str(real.parent)], check=True, capture_output=True)
    work.clean([str(tmp_path / "t")])
    assert real.exists()


def test_the_old_kind_goes_too_but_only_in_the_programs_own_folder(tmp_path):
    old = work.usual() / "999999999"
    (old / "compare").mkdir(parents=True)
    mine = work.usual() / str(os.getpid())
    mine.mkdir()
    work.clean()
    assert not old.exists() and mine.exists()                 # that number is a program that runs


def test_a_folder_half_emptied_stays_the_windows_own(tmp_path):
    d = left_by(tmp_path / work.NAME)
    with open(d / "compare" / "02.jxl", "rb"):                # open in another program: it can't go
        work.clean([str(tmp_path)])
        assert work.is_ours(d)
    work.clean([str(tmp_path)])
    assert not d.exists()


def test_two_windows_at_once(tmp_path):
    """Each in its own folder; one that ends, or empties, leaves the other's."""
    d = tmp_path / "t"
    d.mkdir()
    code = ("import sys,time; sys.path.insert(0, sys.argv[1]); from gui import work; work.free = lambda p: 1 << 40; work.LONGEST = 999; "
            "print(work.settle(sys.argv[2]) or 'ok', flush=True); (work.folder() / 'x.jxl').write_bytes(b'x' * 5000); print(work.folder(), flush=True); "
            "sys.stdin.readline(); work.leave() if sys.argv[3] == 'end' else __import__('os')._exit(1)")
    run = lambda how: subprocess.Popen([sys.executable, "-c", code, str(ROOT), str(d), how], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    a, b = run("end"), run("crash")
    try:
        there = []
        for p in (a, b):
            assert p.stdout.readline().strip() == "ok"
            there.append(Path(p.stdout.readline().strip()))
        assert there[0] != there[1] and work.settle(str(d)) == ""
        (work.folder() / "y.jxl").write_bytes(b"y" * 700)
        assert work.used([str(d)]) == (700, 10000)
        work.empty_now([str(d)])
        assert work.used([str(d)]) == (0, 10000) and all((t / "x.jxl").exists() for t in there)
        a.communicate("\n", 60)
        assert not there[0].exists() and there[1].exists()
        b.communicate("\n", 60)
        assert there[1].exists() and work.used([str(d)]) == (5000, 0)      # it crashed
        work.clean([str(d)])
        assert not there[1].exists() and work.folder().exists()
    finally:
        for p in (a, b):
            p.kill()


def test_many_windows_come_and_go_at_once(tmp_path):
    """Each takes the empty folder around them away when it seems to be the
    last: another one that begins in this instant makes it again."""
    d = tmp_path / "t"
    d.mkdir()
    code = ("import sys; sys.path.insert(0, sys.argv[1]); from gui import work; work.free = lambda p: 1 << 40; work.LONGEST = 999\n"
            "for n in range(60):\n"
            "    why = work.settle(sys.argv[2]); f = work.folder(); (f / 'x').write_bytes(b'x'); assert not why and f.parent.parent.name == 't', (n, why, f); work.leave()")
    ps = [subprocess.Popen([sys.executable, "-c", code, str(ROOT), str(d)], stderr=subprocess.PIPE, text=True) for _ in range(4)]
    for p in ps:
        _, err = p.communicate(timeout=120)
        assert p.returncode == 0, err[-500:]
    assert not list(d.iterdir())


def test_the_end_waits_for_a_file_that_is_still_open(tmp_path):
    f = work.folder() / "x.jxl"
    f.write_bytes(b"x")
    held, there = open(f, "rb"), work.folder()
    threading.Timer(0.6, held.close).start()
    work.leave(over=True)
    try:
        assert not there.exists()
        with pytest.raises(OSError):                          # and nobody makes another one now
            work.folder()
        assert paths.child_env()["PATH"] and not work._held
    finally:
        work._over = False


def test_empty_waits_for_what_nobody_else_waits_for(tmp_path):
    (work.folder() / "x").write_bytes(b"x")
    seen = []

    def reading():
        with work.using():
            began.set()
            time.sleep(0.5)
            seen.append((work.folder() / "x").exists())
    began = threading.Event()
    t = threading.Thread(target=reading)
    t.start()
    began.wait()
    work.empty_now()
    t.join()
    assert seen == [True] and os.listdir(work.folder()) and not (work.folder() / "x").exists()
    assert Path(paths.child_env()["TEMP"]).is_dir()           # programs that are open still have theirs


def test_its_own_files_are_nobodys_photos(tmp_path):
    """The folder lies inside the one that is opened: its JXLs are not listed."""
    photo(tmp_path / "all" / "a.tif")
    left_by(tmp_path / "all" / work.NAME)
    photo(tmp_path / "all" / work.NAME / "his" / "b.tif")
    c = library.Collection([str(tmp_path / "all")], lambda c: None)
    end = time.time() + 60
    while not c.done and time.time() < end:
        time.sleep(0.02)
    assert sorted(i.name for i in c.items) == ["a.tif", "b.tif"]
    c.stop()


# --- the window ---------------------------------------------------------------------------------------

class Pick(shell.NoShell):
    def __init__(self, answer=""):
        super().__init__()
        self.answer = answer

    def pick_folder(self, title):
        return str(self.answer)


@pytest.fixture
def app():
    a = server.App(Pick())
    a.said = []
    told = a.notify
    a.notify = lambda ev: (a.said.append(ev), told(ev))
    yield a
    a.close()


def why(call):
    with pytest.raises(server.Problem) as e:
        call()
    return e.value.key


def saved(tmp_path):
    return json.loads((tmp_path / "data" / "settings.json").read_text("utf-8"))


def test_choosing_and_back(app, tmp_path):
    d = tmp_path / "写真 tmp"
    d.mkdir()
    assert app.call("work", {})["usual"] and app.call("work", {})["chosen"] == ""
    app.shell.answer = d
    w = app.call("work", {"do": "pick"})
    assert (w["chosen"], w["at"], w["usual"], w["why"]) == (str(d), str(d), False, "") and saved(tmp_path)["work"] == str(d)
    assert work.folder().parent == d / work.NAME and app._load_settings()["work"] == str(d)
    app.shell.answer = ""
    assert app.call("work", {"do": "pick"}) == {"cancelled": True} and app.settings["work"] == str(d)
    w = app.call("work", {"do": "usual"})
    assert w["usual"] and app.settings["works"] == [str(d)] and work.folder().parent == work.usual()
    work.leave()
    left_by(d / work.NAME)                                     # by a window that still had the old choice
    work.clean(app.work_places())
    assert not list(d.iterdir())


def test_a_folder_that_cannot_serve_changes_nothing(app, tmp_path):
    lib = photo(tmp_path / "lib" / "a.tif").parent
    app.shell.answer = lib
    assert why(lambda: app.call("work", {"do": "pick"})) == "work.photos" and app.settings["work"] == "" and not app.said
    assert os.listdir(lib) == ["a.tif"]


def test_never_while_something_runs(app, tmp_path):
    class Busy:
        busy = True

        def cancel(self):
            pass

        def wait(self, t=None):
            self.busy = False
    app.shell.answer = tmp_path / "t"
    app.shell.answer.mkdir()
    app.run = Busy()
    (work.folder() / "x").write_bytes(b"x")
    for do in ("pick", "usual", "empty"):
        assert why(lambda: app.call("work", {"do": do})) == "work.busy"
    assert (work.folder() / "x").exists() and app.call("work", {})["busy"]
    app.settings["work"] = str(tmp_path / "gone")
    assert not app._settle() and not app.said                 # nor another place in the middle of it
    app.run = None


def test_a_run_does_not_begin_while_it_is_emptied(app, tmp_path, monkeypatch):
    app.open_paths([str(photo(tmp_path / "lib" / "a.tif").parent)])
    until(lambda: app.col.done and app.about_known.is_set())
    order, inside = [], threading.Event()

    def slowly(places=()):
        inside.set()
        time.sleep(0.6)
        order.append("empty")

    class Run:
        busy = False

        def __init__(self, plan, notify):
            order.append("run")

        def public(self):
            return {}
    monkeypatch.setattr(work, "empty_now", slowly)
    monkeypatch.setattr(server.convert, "Run", Run)
    t = threading.Thread(target=lambda: app.call("work", {"do": "empty"}))
    t.start()
    inside.wait(30)
    app.call("run", {"task": "masters", "kinds": ["tiff"]})
    t.join()
    assert order == ["empty", "run"]


def test_a_folder_that_went_gives_way_with_a_word(app, tmp_path, monkeypatch):
    d = tmp_path / "stick"
    d.mkdir()
    app.shell.answer = d
    app.call("work", {"do": "pick"})
    real = os.path.isdir
    monkeypatch.setattr(work._Held, "there", lambda self: "stick" not in str(self.path))      # pulled out
    monkeypatch.setattr(work.os.path, "isdir", lambda p: "stick" not in str(p) and real(p))
    assert app._settle() and work.folder().parent == work.usual()
    assert [(e["why"], e["chosen"]) for e in app.said if e["t"] == "work"] == [("work.gone", str(d))]
    app._settle()
    assert len([e for e in app.said if e["t"] == "work"]) == 1 and app.settings["work"] == str(d)      # said once, and the choice stays
    monkeypatch.undo()
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(work, "LONGEST", 250)
    app._settle()
    assert work.chosen_now() == str(d) and app.work_why == ""     # it is there again


def test_a_full_disk_is_emptied_first(app, tmp_path, monkeypatch):
    d = tmp_path / "t"
    d.mkdir()
    app.shell.answer = d
    app.call("work", {"do": "pick"})
    big = work.folder() / "big.jxl"
    big.write_bytes(b"x" * 5000)
    monkeypatch.setattr(work, "ROOM_NOW", 4000)
    monkeypatch.setattr(work, "free", lambda p: 100 if big.exists() else 500 * work.GB)
    app._settle()
    assert not big.exists() and work.chosen_now() == str(d) and app.work_why == ""
    monkeypatch.setattr(work, "free", lambda p: 100)           # both are full: nothing is won by a change
    app._settle()
    assert app.work_why == "" and work.chosen_now() == str(d)
    monkeypatch.setattr(work, "free", lambda p: 100 if str(p).startswith(str(d)) else 500 * work.GB)      # full of somebody else's things
    app._settle()
    assert app.work_why == "work.full" and work.folder().parent == work.usual()


def test_a_broken_setting_is_the_usual_place(tmp_path):
    f = tmp_path / "data" / "settings.json"
    f.parent.mkdir(exist_ok=True)
    for bad in (3, "relative", "C:x", "", None, ["C:\\"], "D:\\a\0b", "Q:\\" + "x" * 2000):
        f.write_text(json.dumps({"work": bad, "works": [bad], "hints": [bad, "slow"], "grid": bad}), "utf-8")
        a = server.App(shell.NoShell())
        assert (a.settings["work"], a.settings["works"], a.settings["hints"]) == ("", [], ["slow"]), bad
        assert work.folder().parent == work.usual()
        a.close()


def test_new_photos_never_go_in_there(app, tmp_path):
    app.open_paths([str(photo(tmp_path / "lib" / "a.tif").parent)])
    app.shell.answer = work.folder() / "x"
    assert why(lambda: app.call("out", {"task": "masters"})) == "work.not_out"


# --- what it says by itself -----------------------------------------------------------------------------

def test_too_little_room_for_what_is_about_to_be_made(app, tmp_path, monkeypatch):
    app.open_paths([str(photo(tmp_path / "lib" / "a.tif", 1200).parent)])
    until(lambda: app.col.done)
    ask = lambda task="phone": app.call("plan", {"task": task, "opts": {}, "kinds": ["tiff"]})["work"]
    need = ask()["need"]
    assert need == 1200 * 1600 * 12 + (200 << 20) and not ask()["short"]
    monkeypatch.setattr(work, "free", lambda p: need - 1)
    assert ask()["short"] and ask()["free"] == need - 1
    monkeypatch.setattr(work, "free", lambda p: 0)             # Windows does not say: nothing is said either
    assert not ask()["short"]


def test_the_passing_files_of_many_at_a_time(tmp_path):
    class I:
        kind, ok, unread, rel, treat, pages = "tiff", True, False, "", "", None

        def __init__(self, n, w):
            self.id = self.name = f"{n}.tif"
            self.path, self.w, self.h, self.size = str(tmp_path / self.id), w, 1000, 5
    items = [I(n, w) for n, w in enumerate((1000, 5000, 3000))]
    plan = lambda lanes, task="srgb": convert.Plan(items, task, {"lanes": lanes}, str(tmp_path / "o"))
    assert convert.passing(plan(1)) == 5000 * 1000 * 12 + (200 << 20)
    assert convert.passing(plan(2, "masters")) == 8000 * 1000 * 8 + (200 << 20)
    assert convert.passing(convert.Plan([], "srgb", {}, str(tmp_path / "o"))) == 0


HDD, SSD = frozenset({1}), frozenset({2})


@pytest.mark.parametrize("here,photos,others,said", [
    ((HDD, True), (HDD, True), {"C:": ((SSD, False), 90)}, {"drive": "X:", "better": "C:", "free": 90 * work.GB}),
    ((HDD, True), (HDD, True), {"C:": ((SSD, False), 90), "E:": ((SSD, False), 200)}, {"drive": "X:", "better": "E:", "free": 200 * work.GB}),
    ((HDD, True), (HDD, True), {"C:": ((SSD, False), 5)}, None),            # no room there
    ((HDD, True), (HDD, True), {"C:": ((SSD, None), 90)}, None),            # Windows does not say what it is
    ((HDD, True), (HDD, True), {"D:": ((HDD, True), 900)}, None),           # nothing better
    ((HDD, True), (SSD, False), {"C:": ((SSD, False), 90)}, None),          # two disks
    ((HDD, True), (frozenset(), None), {"C:": ((SSD, False), 90)}, None),   # the network
    ((SSD, False), (SSD, False), {"C:": ((SSD, False), 90)}, None),         # an SSD does not mind
    ((HDD, None), (HDD, None), {"C:": ((SSD, False), 90)}, None)])
def test_one_hard_disk_for_both(monkeypatch, here, photos, others, said):
    monkeypatch.setattr(work, "_base", lambda: Path("X:/w"))
    disk = lambda p: here if p.startswith("X:") else photos if p.startswith("P:") else others[p[:2]][0]
    assert work.slow_beside("P:\\a.tif", disk, lambda: list(others), lambda p: others[p[:2]][1] * work.GB) == said


def test_it_is_said_once(app, tmp_path, monkeypatch):
    app.open_paths([str(photo(tmp_path / "lib" / "a.tif").parent)])
    until(lambda: app.col.done)
    s = {"drive": "D:", "better": "C:", "free": 1}
    monkeypatch.setattr(work, "slow_beside", lambda p: s)
    ask = lambda: app.call("plan", {"task": "masters", "opts": {}, "kinds": ["tiff"]})["work"]["slow"]
    assert ask() == ask() == s                                 # as long as the page is open
    app.call("settings", {"hint": "slow"})
    assert ask() is None and saved(tmp_path)["hints"] == ["slow"]
    app.call("settings", {"hint": "rubbish"})
    assert app.settings["hints"] == ["slow"]


def test_this_computers_disks_are_read():
    n, turns = work.disk(str(ROOT))
    assert n and turns in (True, False, None) and work.drive(ROOT) in work.drives()
    assert work.disk("\\\\server\\x") == (frozenset(), None) == work.disk("1:\\")


def until(f, seconds=120, says=lambda: ""):
    end = time.time() + seconds
    while not f():
        assert time.time() < end, says()
        time.sleep(0.02)


# --- for real -------------------------------------------------------------------------------------------------

@needs
@pytest.mark.parametrize("name", ["plain", "一時 📷 [x] & y"])
def test_compare_and_convert_work_from_there(app, tmp_path, name):
    lib, d = photo(tmp_path / "lib" / "写真 [a].tif", 400).parent, tmp_path / name
    d.mkdir()
    app.shell.answer = d
    app.call("work", {"do": "pick"})
    app.open_paths([str(lib)])
    until(lambda: app.col.done)
    before = sorted(os.listdir(lib))
    it = app.col.items[0]
    app.call("open", {"id": it.id})
    app.call("want", {"id": it.id, "d": 1, "e": 3})
    r = app.compare.photos[it.id].result(1.0, 3)
    until(lambda: r.score is not None or r.state == "error" or r.unmeasured, says=r.public)
    assert r.state == "done" and not r.unmeasured, r.public()
    assert Path(r.file).is_relative_to(d) and app.call("work", {})["used"] > 0
    w = app.call("work", {"do": "empty"})
    assert w["used"] == 0 and not app.compare.photos and why(lambda: app.call("want", {"id": it.id, "d": 1, "e": 3})) == "err.gone"
    app.call("open", {"id": it.id})                               # and it works again after it
    app.call("want", {"id": it.id, "d": 1, "e": 3})
    r = app.compare.photos[it.id].result(1.0, 3)
    until(lambda: r.size or r.state == "error", says=r.public)
    assert r.state == "done"
    for task in ("phone", "masters"):
        app.call("run", {"task": task, "opts": {"e": 3}, "kinds": ["tiff"]})
        app.run.wait(300)
        assert app.run.failed == [] and len(app.run.ok) == 1 and not app.run.full
    assert sorted(os.listdir(lib)) == before
    app.close()
    work.leave()
    assert not list(d.iterdir())


@needs
def test_a_run_whose_folder_goes_says_so_and_does_not_change_it(app, tmp_path, monkeypatch):
    photo(tmp_path / "lib" / "a.tif")
    app.open_paths([str(tmp_path / "lib")])
    until(lambda: app.col.done)
    plan = convert.plan_of(app, {"task": "phone", "kinds": ["tiff"]})

    def gone(*a, **k):
        monkeypatch.setattr(work, "there", lambda: False)
        raise FileNotFoundError(2, "The system cannot find the path specified")
    monkeypatch.setattr(convert.Run, "_serve", gone)
    r = convert.Run(plan, lambda ev: None)
    r.wait(60)
    p = r.public()
    assert p["lost"] and p["failed"][0]["key"] == "fail.work" and not p["full"]


@pytest.mark.parametrize("work_free,out_free,same,said", [
    (10, 10**12, False, ("work", False)), (10**12, 10, False, ("out", False)), (10, 10, True, ("out", True))])
def test_which_disk_was_full(tmp_path, monkeypatch, work_free, out_free, same, said):
    class I:
        id, kind, ok, unread, rel, treat, name, w, h, size, bits, grey, pages = "1", "tiff", True, False, "", "", "a.tif", 9, 9, 9, 16, False, None
        path = str(tmp_path / "a.tif")
    monkeypatch.setattr(work, "free", lambda p: work_free)
    monkeypatch.setattr(convert, "room", lambda p: out_free)
    monkeypatch.setattr(work, "drive", lambda p: "C:" if same or "out" not in str(p) else "D:")
    monkeypatch.setattr(convert, "lanes_that_fit", lambda p, n: n)

    def full(*a, **k):
        raise RuntimeError("cjxl: No space left on device")
    monkeypatch.setattr(convert.Run, "_one", full)
    r = convert.Run(convert.Plan([I()], "srgb", {}, str(tmp_path / "out")), lambda ev: None)
    r.wait(60)
    f = r.public()["full"]
    assert (f["what"], f["both"]) == said and f["drive"] == ("D:" if said[0] == "out" and not same else "C:")


# --- the two folders of the user's own jxl-photo ------------------------------------------------------------------

def test_the_folders_sync_uses_are_shown_and_nothing_is_written(tmp_path, monkeypatch, app):
    from test_gui_today import job, sums, write_list
    from gui import toolkit, today
    kit, lib, t, s = (tmp_path / n for n in ("kit", "lib", "his temp", "his ssd"))
    for d in (kit, lib, t, s):
        d.mkdir()
    copy_scripts(kit)
    photo(lib / "TIFF16" / "a.tif")
    write_list(kit / "m.csv", [(lib, "", 7, "tiff2jxl", "TIFF16", "16B_JXL")])
    presets = {"ONE": job("tiff", "jxl", kit / "m.csv", "jxl_tiff_encoder", last_distance=0.1, last_staging=str(s)),
               "TWO": job("tiff", "jxl", kit / "m.csv", "jxl_tiff_encoder", last_distance=0.1),
               "BACK": job("jxl", "tiff", kit / "m.csv", "jxl_tiff_decoder", last_staging="relative")}
    (kit / toolkit.CONFIG).write_text(json.dumps({"presets": presets}), "utf-8")
    (kit / toolkit.SETTINGS).write_text(json.dumps({"jxl_tiff_encoder": {"TEMP_DIR": str(t), "TEMP2_DIR": str(tmp_path / "not there")}}), "utf-8")
    monkeypatch.delenv("JXLPHOTO_SETTINGS", raising=False)
    before = sums(kit)
    assert app.call("work", {})["sync"] is None                  # a new user sees nothing of it
    app.shell.answer = kit
    app.call("toolkit", {})
    until(lambda: app.today.presets and not app.today.reading)
    w = app.call("work", {})["sync"]
    by = lambda k: {x["path"]: (x["presets"], x["there"]) for x in w[k]}
    assert by("staging") == {str(s): (["ONE"], True), str(tmp_path / "not there"): (["TWO"], False), "": (["BACK"], False)}
    assert by("temp") == {str(t): (["ONE", "TWO"], True), "": (["BACK"], False)}
    assert sums(kit) == before
    app.settings["work"] = str(lib)                            # a folder that is Sync's, chosen before it was
    app._settle()
    assert app.work_why == "work.photos" and work.folder().parent == work.usual()


def test_the_words_are_there():
    words = parts.words()
    said = set(re.findall(r'"(work\.[a-z_]+)"', "".join(Path(m.__file__).read_text("utf-8") for m in (work, server, convert, compare))))
    assert len(said) >= 11 and said <= set(words)
