"""The window begun on a page: FOLDER --page=sync (gui/app.py, gui/server.py: _begin_at,
gui/web/today.js: begun). photo-backup starts it so for a folder with newer exports.

  the command line                                what Sync shows
  a folder a preset makes JXLs in                 its card, picked
  one around such a folder, or below it           the same; of several the first card
  one no preset knows, or no preset at all        the page of a new routine, filled in with it
  presets that can't be read                      that they can't; no new routine beside it
  a folder that is gone                           that it is gone, and where it was
  a file, two folders, no folder                  Sync, as when one goes there by hand
  the folder of the window's passing files        the same
  something was pressed there meanwhile           what was pressed
  --page=sync first                               no window: the first word is for the menu
  the folder alone, or with another --word        Photos, as always
Never: a look, a run, a file written beside photos, a folder more among the recent ones.
"""
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import app as start, make, menu, others, paths, server, shell, work  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_today import kit, until  # noqa: E402,F401

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
PAGE = "--page=sync"
GONE = next(f"{c}:\\gone\\2026" for c in "QB" if not os.path.exists(f"{c}:\\"))


def tree(folder):
    return {str(f.relative_to(folder)): (hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else "", f.stat().st_mtime_ns) for f in Path(folder).rglob("*")}


@pytest.fixture
def begin(tmp_path, monkeypatch):
    """begin(FOLDER...): the program as its command line starts it, up to the page."""
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(server.toolkit, "in_use", lambda: "")
    apps = []

    def go(*picked, page="sync", sure=True):
        apps.append(server.App(shell.NoShell(), list(map(str, picked)), page))
        if sure:
            until(lambda: apps[-1].at["sure"], 30)
        return apps[-1]
    yield go
    for a in apps:
        a.close()


def presets(monkeypatch, *rows, reading=0.0, error="", problem=""):
    """Today has these presets, (name, origin, dest, source, after ...), and `reading` seconds to read them."""
    found = [{"name": n, "origin": o, "dest": d, "after": list(after), "rows": [{"src": str(s), "dst": "", "mode": 2}]} for n, o, d, s, *after in rows]

    def use(self, folder, read=True):
        self.folder, self.reading = str(ROOT), True

        def later():
            time.sleep(reading)
            self.presets, self.error, self.problem, self.reading = found, error, problem, False
        threading.Thread(target=later, daemon=True).start()
    monkeypatch.setattr(server.today.Today, "use", use)
    monkeypatch.setattr(server.today.Today, "public", lambda self: {})


# --- which card, or which folder ----------------------------------------------------------------------------------

def test_the_card_that_looks_after_the_folder(begin, monkeypatch, tmp_path):
    a, b, c = (tmp_path / "Fotos 写真" / n for n in ("a", "b", "c"))
    (a / "deep").mkdir(parents=True), b.mkdir(), c.mkdir(), (tmp_path / "Fotos 写真" / "a2").mkdir()
    presets(monkeypatch, ("copies", "jxl", "jxl", a), ("back", "jxl", "tiff", a), ("small", "jpeg", "jpeg", a), ("masters b", "tiff", "jxl", b), ("masters a", "tiff", "jxl", a), ("jpegs a", "jpeg", "jxl", a), reading=0.4)
    for at, card in ((a, "masters a"), (a / "deep", "masters a"), (a.parent, "masters b"), (b, "masters b"), (str(a).upper(), "masters a"), (str(a) + "\\", "masters a")):
        w = begin(at)
        assert (w.at["pick"], w.at["gone"], w.make.draft) == (card, False, None), at
    for at in (c, a.parent / "a2"):                          # beside them, also with a name that begins the same
        w = begin(at)
        assert w.at["pick"] == "" and w.make.draft.source == str(at)


def test_the_first_card_is_the_first_on_the_page(begin, monkeypatch, tmp_path):
    """A step that reads another's results stands behind it, whatever the file says first."""
    presets(monkeypatch, ("second", "tiff", "jxl", tmp_path, "first"), ("first", "jpeg", "jxl", tmp_path))
    assert begin(tmp_path).at["pick"] == "first"


def test_no_routine_yet_the_page_of_a_new_one(begin, tmp_path):
    at = tmp_path / "São Paulo & café"
    at.mkdir()
    a = begin(at)
    assert a.at == {"folder": str(at), "gone": False, "pick": "", "sure": True} and a.get_state({})["at"] == a.at
    assert a.make.draft.source == str(at) and a.col is None and a.today.last is None and not a.today.busy and a.settings["recent"] == []


@pytest.mark.parametrize("why", [{"error": "cut"}, {"problem": "tk.config"}])
def test_presets_that_cannot_be_read_get_no_new_routine_beside_them(begin, monkeypatch, tmp_path, why):
    presets(monkeypatch, **why)
    a = begin(tmp_path)
    assert a.at["pick"] == "" and a.make.draft is None


def test_what_is_no_folder(begin, tmp_path):
    f = tmp_path / "a.jpg"
    f.write_bytes(b"x")
    a = begin(GONE)
    assert a.at == {"folder": GONE, "gone": True, "pick": "", "sure": True} and a.make.draft is None
    for picked in ((), (f,), (tmp_path, tmp_path), (GONE, tmp_path)):
        a = begin(*picked)
        assert a.at == {"folder": "", "gone": False, "pick": "", "sure": True} and a.make.draft is None and a.col is None


def test_not_the_folder_of_the_passing_files(begin):
    at = Path(work.usual())
    at.mkdir(parents=True, exist_ok=True)
    assert begin(at).make.draft is None


def test_whoever_was_quicker_keeps_what_was_chosen(begin, monkeypatch, tmp_path):
    (tmp_path / "mine").mkdir(), (tmp_path / "theirs").mkdir()
    presets(monkeypatch, reading=1.0)
    a = begin(tmp_path / "theirs", sure=False)
    assert not a.at["sure"]
    a.make.begin(make.Draft(a, str(tmp_path / "mine")))
    until(lambda: a.at["sure"], 30)
    assert a.make.draft.source == str(tmp_path / "mine")


def test_a_window_that_is_closed_meanwhile_begins_nothing(begin, monkeypatch, tmp_path):
    presets(monkeypatch, reading=0.5)
    a = begin(tmp_path, sure=False)
    a.close()
    time.sleep(1)
    assert a.make.draft is None and not a.at["sure"]


# --- the command line ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("argv,picked,page", [
    (["E:\\a", PAGE], ["E:\\a"], "sync"), (["E:\\a", PAGE, "--no-window"], ["E:\\a"], "sync"), (["E:\\a"], ["E:\\a"], ""), ([], [], ""), (["E:\\a", "E:\\b.tif"], ["E:\\a", "E:\\b.tif"], ""),
    (["E:\\a", "--page=lists"], ["E:\\a"], ""), (["E:\\a", "--page=sync2"], ["E:\\a"], ""), (["E:\\a", "--page"], ["E:\\a"], ""), (["E:\\a", "--other"], ["E:\\a"], ""),
    (["E:\\a", "--page", "sync"], ["E:\\a", "sync"], "")])
def test_what_the_words_say(monkeypatch, argv, picked, page):
    class Enough(Exception):
        pass
    got = []

    def app(sh, *a):
        got.extend(a)
        raise Enough
    monkeypatch.setattr(server, "App", app)
    monkeypatch.setattr(start.shell, "choose", lambda: (shell.NoShell(), ""))
    with pytest.raises(Enough):
        start.main(argv)
    assert got == [picked, page]


def test_the_first_word_alone_is_for_the_menu():
    assert menu.asked([PAGE]) and menu.asked([PAGE, "E:\\a"]) and not menu.asked(["E:\\a", PAGE])


@pytest.mark.parametrize("first", [["python.exe", "-B", "D:\\p\\jxl_photo_gui.pyw"], ["D:\\p\\jxl-photo.exe"]])
def test_it_is_known_as_a_window(first):
    """Else a run of the scripts below it would count as somebody's own (others.py: at_work)."""
    assert others._is_window([*first, "E:\\Fotos 写真", PAGE])


def test_what_photo_backup_looks_for():
    """It tells by these two files, without starting anything, whether there is a window with Sync,
    and "Make these again...": neither may be moved or renamed without a word to it."""
    assert (ROOT / "gui" / "web" / "pages" / "sync.html").is_file() and (ROOT / "gui" / "web" / "strings" / "exported.json").is_file()


def begun(tmp_path, *argv, data="data"):
    """What the real program says of itself, started with these words in this order."""
    e = {**os.environ, "JXLGUI_DATA": str(tmp_path / data), "PYTHONUNBUFFERED": "1", "JXLPHOTO_NO_UPDATE_CHECK": "1", "JXLPHOTO_PROGRAMS": "", "JXLGUI_PRESETS": "beside"}
    p = subprocess.Popen([sys.executable, "-B", str(ROOT / "jxl_photo_gui.pyw"), *map(str, argv), "--no-window"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=e,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        url = p.stdout.readline().strip()
        if not url:
            return p.wait(30), p.stderr.read()

        def state():
            with urllib.request.urlopen(url.replace("/?t=", "/api/state?t="), timeout=30) as r:
                return json.load(r)
        end = time.time() + 60
        while (s := state())["at"] and not s["at"]["sure"] or s["photos"] and not s["photos"]["done"]:
            assert time.time() < end
            time.sleep(0.1)
        return s
    finally:
        p.kill()
        p.wait()
        p.stdout.close(), p.stderr.close()


def test_the_program_itself(tmp_path):
    at = tmp_path / "Fotos 写真 & café"
    at.mkdir()
    (at / "a.jpg").write_bytes(b"x")
    before = tree(at)
    s = begun(tmp_path, at, PAGE)
    assert s["at"] == {"folder": str(at), "gone": False, "pick": "", "sure": True} and s["photos"] is None and s["make"]["draft"]["source"] == str(at) and s["settings"]["recent"] == []
    s = begun(tmp_path, at)
    assert s["at"] is None and s["photos"]["root"] == str(at) and s["make"]["draft"] is None and [r["path"] for r in s["settings"]["recent"]] == [str(at)]
    code, said = begun(tmp_path, PAGE, at)
    assert code == 2 and "http" not in said
    assert tree(at) == before


# --- the page -----------------------------------------------------------------------------------------------------

needs_edge = pytest.mark.skipif(not EdgeShell.find_browser(), reason="needs a browser")
SEEN = "({screen: App.screen, card: $('.preset.on b')?.textContent || '', filled: $('#make .out')?.textContent || '', toast: $('#toast').hidden ? '' : $('#toast p').textContent})"


def told(s):
    s.wait("Today.told", 120)
    time.sleep(0.3)
    return s.js(SEEN)


@needs_edge
def test_sync_with_the_card_of_the_folder(tmp_path, kit):  # noqa: F811
    """A real jxl-photo folder with its presets; the folder of the photos lies below that of the list."""
    data, at = tmp_path / "data", kit.lib / "2024" / "Kyoto [final]" / "_EXPORT"
    data.mkdir()
    (data / "settings.json").write_text(json.dumps({"toolkit": str(kit.folder)}), "utf-8")
    before = tree(kit.lib)
    with drive.Session([at, PAGE], data=data) as s:
        got = told(s)
        s.wait("Today.s.presets.length", 60)
        assert {**got, **s.js(SEEN)} == {"screen": "today", "card": "MASTERS", "filled": "", "toast": ""}
        assert s.js("[Today.s.look, Today.s.routine, Today.s.busy, Object.keys(Today.s.results).length, App.photos?.items.length || 0]") == [None, None, False, 0, 0]
        assert not s.log, s.log
    assert tree(kit.lib) == before


@needs_edge
def test_presets_and_none_for_this_folder(tmp_path, kit):  # noqa: F811
    """The page of a new routine lies over the cards, and closing it leads to them."""
    data, at = tmp_path / "data", tmp_path / "Outra pasta"
    data.mkdir(), at.mkdir()
    (data / "settings.json").write_text(json.dumps({"toolkit": str(kit.folder)}), "utf-8")
    with drive.Session([at, PAGE], data=data) as s:
        told(s)
        s.wait("Today.s.presets.length", 60)
        assert s.js(SEEN) == {"screen": "today", "card": "", "filled": str(at), "toast": ""}
        s.js("Make.show(false)")
        s.wait("$('.preset.on') && !Make.d", 30)


@needs_edge
def test_sync_filled_in_and_what_comes_late(tmp_path):
    at = tmp_path / "Exportadas 写真"
    at.mkdir()
    with drive.Session([at, PAGE], data=tmp_path / "data") as s:
        assert told(s) == {"screen": "today", "card": "", "filled": str(at), "toast": ""}
        late = "Today.told = false; Today.chosen = %s; Today.pick = 'mine'; Make.open = false; App.handlers.at.forEach(f => f({folder: 'E:\\\\x', gone: false, pick: 'theirs', sure: %s}))"
        for chosen, sure, pick in (("false", "true", "theirs"), ("true", "true", "mine"), ("false", "false", "mine")):
            s.js(late % (chosen, sure))
            assert s.js("Today.pick") == pick, (chosen, sure)
        s.js("Today.chosen = false; go('photos')")
        s.js(late % ("false", "true"))
        assert s.js("App.screen") == "photos"                # it never leads anybody away
        s.js("go('today')")
        s.js("window.sent = []; post = async (p, b) => { sent.push([p, b.do]); return Make.s; }")       # (nothing reaches the server: its folder dialog is a real one, also with --no-window)
        s.click("#mk-place")
        assert s.js("[Today.chosen, sent]") == [True, [["make", "place"]]]
        s.cdp("Page.reload")
        time.sleep(0.5)
        s.wait("document.documentElement?.dataset.ready")
        assert told(s)["screen"] == "today"


@needs_edge
def test_a_folder_that_is_gone_is_named(tmp_path):
    with drive.Session([GONE, PAGE], data=tmp_path / "data") as s:
        got = told(s)
        assert got["screen"] == "today" and GONE in got["toast"] and got["card"] == ""
        assert s.js("Make.d") is None


@needs_edge
def test_the_folder_alone_opens_in_photos(tmp_path):
    (tmp_path / "lib").mkdir()
    with drive.Session([tmp_path / "lib"], data=tmp_path / "data") as s:
        assert s.js("[App.screen, App.state.at, !!Today.told]") == ["photos", None, False]
