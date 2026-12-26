"""The window as a program (gui/): where it opens, how it closes, what it may
start, and the packed build when there is one (dist/jxl-photo)."""
import json
import os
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
imagecodecs = pytest.importorskip("imagecodecs")

from gui import convert, engine, imaging, library, paths, program, server, shell, toolkit  # noqa: E402

EXE = ROOT / "dist" / "jxl-photo" / "jxl-photo.exe"
MAIN, SECOND = (0, 0, 3840, 2080), (3840, 0, 2560, 1392)


# --- where the window opens ------------------------------------------------------

def test_the_window_comes_back_where_it_was():
    assert shell.fit_place([100, 50, 1500, 900, False], [MAIN, SECOND]) == [100, 50, 1500, 900]
    assert shell.fit_place([4000, 100, 1500, 900, True], [MAIN, SECOND]) == [4000, 100, 1500, 900]


@pytest.mark.parametrize("place", [
    [4000, 100, 1500, 900, False],          # its screen is not there any more
    [3790, 100, 1500, 900, False],          # only a sliver would show
    [100, -700, 1500, 900, False],          # the title bar is above the screen
    [100, 2070, 1500, 900, False],          # ... or below it
    [-32000, -32000, 1500, 900, False]])
def test_a_window_out_of_reach_goes_to_the_main_screen(place):
    x, y, w, h = shell.fit_place(place, [MAIN])
    assert 0 <= x and 0 <= y and x + w <= MAIN[2] and y + h <= MAIN[3] and (w, h) == (1500, 900)


@pytest.mark.parametrize("place", [None, [], [1, 2], ["a", 0, 0, 0, False], [0, 0, 0, 0, False]])
def test_no_place_or_a_broken_one_is_the_middle(place):
    assert shell.fit_place(place, [MAIN], [2160, 1350]) == [840, 365, 2160, 1350]


def test_a_window_larger_than_the_screen_is_made_to_fit():
    x, y, w, h = shell.fit_place([0, 0, 3000, 2000, False], [(0, 0, 1366, 728)])
    assert w <= 1366 + 16 and h <= 728 + 16
    x, y, w, h = shell.fit_place(None, [(0, 0, 1366, 728)], [1440, 900])
    assert x >= 0 and y >= 0 and x + w <= 1366 and y + h <= 728


# --- its name and version -----------------------------------------------------------

def test_the_version_is_written_in_one_place(tmp_path):
    import re
    v = paths.version()
    assert v == re.search(r'^TOOLKIT_VERSION = "(.+)"', (ROOT / "jxl_photo_common.py").read_text("utf-8"), re.M)[1]
    assert shell.title() == f"JXL Photo {v}" and shell.title("44%", "", "55/120 - SRGB (3/5)") == f"44% - 55/120 - SRGB (3/5) - JXL Photo {v}"
    for f in (ROOT / "gui").rglob("*"):
        if f.suffix in (".py", ".js", ".html", ".json", ".spec"):
            assert v not in f.read_text("utf-8"), f
    assert paths.version_of(tmp_path / "no.py") == ""


def test_the_window_is_known_by_its_name_at_any_version():
    from gui.dev.drive import is_title
    for t in ("JXL Photo", "JXL Photo 2.31.2", "JXL Photo 3.0.0-beta1", "44% - 55/120 - SRGB (3/5) - JXL Photo 3.0.0-beta1", "3% - A - B - JXL Photo"):
        assert is_title(t), t
    for t in ("", "JXL Photo-gui", "JXL Photo - Explorer", "my JXL Photo 3", "JXL Photographer 1", "JXL Photo set aside", "jxl-photo"):
        assert not is_title(t), t


# --- settings ------------------------------------------------------------------------

@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    sh = shell.NoShell()
    sh.stopped = threading.Event()
    sh.stop = sh.stopped.set
    a = server.App(sh)
    yield a
    a.close()


def test_settings_of_the_window_are_checked(app, tmp_path):
    f = tmp_path / "data" / "settings.json"
    f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps({"window": [1, 2, "x", 4, True], "d": "lots", "e": True, "hinted": 1}), "utf-8")
    s = app._load_settings()
    assert (s["window"], s["d"], s["e"], s["hinted"]) == (None, 0.1, 7, True)
    f.write_text(json.dumps({"window": [-5, 2, 900, 700, True], "d": 99, "e": 40}), "utf-8")
    s = app._load_settings()
    assert (s["window"], s["d"], s["e"]) == ([-5, 2, 900, 700, True], 25.0, 9)


def test_the_place_is_saved_at_the_end(app, tmp_path):
    app.shell.place = [10, 20, 1000, 700, False]
    app.close()
    assert json.loads((tmp_path / "data" / "settings.json").read_text("utf-8"))["window"] == [10, 20, 1000, 700, False]


# --- closing during a run ---------------------------------------------------------------

class FakeRun:
    busy, cancelled, heard = True, False, False

    def cancel(self):
        self.cancelled = True

    def wait(self, timeout=None):
        self.busy = False


def test_closing_asks_only_during_a_run_and_ends_it_cleanly(app):
    import queue
    assert app.may_close()                                   # nothing is going on
    app.run = FakeRun()
    assert app.may_close()                                   # no page to ask in: close() waits
    page = queue.Queue()
    app.clients.append(page)
    assert not app.may_close() and page.get()["t"] == "closing"
    app.call("close", {"do": "stay"})
    assert not app.run.cancelled and not app.shell.stopped.is_set()
    app.call("close", {"do": "finish"})
    assert app.run.cancelled and not app.shell.stopped.is_set()      # photos under way first
    app.run.busy = False
    app._run_event({"t": "run", "state": "done", "progress": 1.0})
    assert app.shell.stopped.is_set()


# --- dropped files -------------------------------------------------------------------------

def test_a_drop_waits_for_the_files_and_takes_them_once():
    w = shell.OwnWindow()

    def later():
        time.sleep(0.2)
        with w._drop_cond:
            w._drops = ["C:\\Users\\a\\Desktop\\one.tif", "E:\\b\\Fotos"]
            w._drop_cond.notify_all()
    threading.Thread(target=later).start()
    assert w.dropped(["one.tif", "Fotos"]) == ["C:\\Users\\a\\Desktop\\one.tif", "E:\\b\\Fotos"]
    assert w._drops == []


# --- copies from JXL -------------------------------------------------------------------------

def test_phone_copies_are_the_owners_recipe():
    o = convert.clean_options("phone", {})
    assert (o["format"], o["long"], o["sharpen"], o["d"], o["e"]) == ("jxl", 3072, "screen", 1.0, 7)
    c = engine.recompress_cmd("E:/x/a.jxl", "E:/y", o["d"], o["e"], icc="sRGB", long_side=o["long"],
                              sharpen=o["sharpen"])
    pairs = dict(zip(c, c[1:]))
    assert (pairs["--output-icc"], pairs["--resize-long"], pairs["--sharpen"], pairs["--distance"]) == \
        ("sRGB", "3072", "screen", "1")
    assert "--no-rederive-on-encode-change" in c


@pytest.mark.parametrize("fmt,ext", [("jxl", ".jxl"), ("jpeg", ".jpg")])
def test_a_jxl_master_becomes_a_copy_never_a_master(tmp_path, fmt, ext):
    it = library.Item("1", str(tmp_path / "in" / "a.jxl"), "", 10)
    p = convert.Plan([it], "phone", {"format": fmt}, str(tmp_path / "out"))
    assert [n for _, _, n in p.todo] == ["a" + ext]
    p = convert.Plan([it], "masters", {}, str(tmp_path / "out"))
    assert not p.todo and p.notfor[0][1] == "why.already_jxl"


def test_a_copy_into_the_masters_own_folder_is_never_written(tmp_path):
    (tmp_path / "a.jxl").write_bytes(b"mine")
    it = library.Item("1", str(tmp_path / "a.jxl"), "", 4, (tmp_path / "a.jxl").stat().st_mtime_ns)
    p = convert.Plan([it], "phone", {}, str(tmp_path))
    assert not p.todo and p.exists == [it]
    with pytest.raises(engine.Refused):
        engine.recompress_cmd(it.path, str(tmp_path), 1, 7, icc="sRGB", long_side=3072)


@pytest.mark.parametrize("w,h", [(8, 8), (256, 256), (600, 400), (1201, 801), (8256, 5504), (90, 3000), (640, 360)])
@pytest.mark.parametrize("bits", [8, 16])
def test_the_size_of_a_jxl_is_read_from_its_header(tmp_path, w, h, bits):
    a = np.zeros((h, w, 3), np.uint8 if bits == 8 else np.uint16)
    f = tmp_path / "a.jxl"
    for kw in ({"usecontainer": False}, {"usecontainer": True}):
        f.write_bytes(imagecodecs.jpegxl_encode(a, lossless=True, effort=1, **kw))
        assert imaging.jxl_facts(f) == {"w": w, "h": h, "bits": bits}


def test_what_is_not_a_jxl_is_not_ok(tmp_path):
    for n, b in (("a.jxl", b""), ("b.jxl", b"\xff\x0a"), ("c.jxl", b"\0\0\0\x0cJXL \r\n\x87\n\0\0\0\0ftyp"),
                 ("d.jxl", b"MZ" * 50)):
        (tmp_path / n).write_bytes(b)
        it = library.Item("1", str(tmp_path / n), "", 1)
        it.read_facts()
        assert not it.ok, n


@pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs the tools")
@pytest.mark.parametrize("fmt", ["jxl", "jpeg"])
def test_a_real_phone_copy_of_a_jxl(app, tmp_path, fmt):
    y, x = np.mgrid[0:400, 0:600]
    a = np.stack([x * 100, y * 150, (x + y) * 60], -1).astype(np.uint16)
    src = tmp_path / "Kyoto [final] 100%"
    src.mkdir()
    (src / "a.jxl").write_bytes(imagecodecs.jpegxl_encode(a, lossless=True))
    before = (src / "a.jxl").read_bytes()
    app.open_paths([str(src)])
    end = time.time() + 60
    while not app.col.done and time.time() < end:
        time.sleep(0.02)
    app.about_known.wait(60)
    app.call("run", {"task": "phone", "kinds": ["jxl"], "opts": {"format": fmt, "long": 320}})
    app.run.wait(120)
    r = app.run.public()
    assert (r["ok"], r["failed_n"]) == (1, 0), r
    out = tmp_path / "Kyoto [final] 100% - Smaller copies"
    made = list(out.iterdir())
    assert [f.name for f in made] == ["a.jxl" if fmt == "jxl" else "a.jpg"]
    b = (imagecodecs.jpegxl_decode if fmt == "jxl" else imagecodecs.jpeg_decode)(made[0].read_bytes())
    assert max(b.shape[:2]) == 320
    assert (src / "a.jxl").read_bytes() == before


# --- the program as a child of itself ---------------------------------------------------------

def test_only_the_scripts_can_be_started_that_way(tmp_path, capsys):
    evil = tmp_path / "jxl_tiff_encoder.py"
    evil.write_text("raise SystemExit(77)", "utf-8")
    assert program.child([str(evil)]) == 2
    assert program.child([str(paths.SCRIPTS_DIR / "gui" / ".." / "tests" / "x.py")]) == 2
    assert program.child(["--child", "server"]) == 1
    assert "not one of" in capsys.readouterr().err


def test_a_child_starts_nothing_with_a_console():
    code = ("import subprocess, sys; sys.path.insert(0, sys.argv[1]);"
            "from gui import program; seen = []; real = subprocess.Popen.__init__\n"
            "def spy(self, *a, **k): seen.append(k.get('creationflags', 0)); real(self, *a, **k)\n"
            "subprocess.Popen.__init__ = spy; program._no_console_windows()\n"
            "subprocess.run(['cmd', '/c', 'exit'], creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)\n"
            "subprocess.check_output('ver', shell=True); print(seen)")
    out = subprocess.run([sys.executable, "-c", code, str(ROOT)], capture_output=True, text=True)
    flags = json.loads(out.stdout)
    assert flags == [subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
                     subprocess.CREATE_NO_WINDOW], out.stderr


@pytest.mark.skipif(not EXE.exists(), reason="not built")
class TestPacked:
    env = {k: v for k, v in os.environ.items() if k.upper() in
           ("SYSTEMROOT", "TEMP", "TMP", "LOCALAPPDATA", "USERPROFILE", "APPDATA", "PROGRAMDATA")}
    env["PATH"] = r"C:\Windows\System32"

    @pytest.fixture(autouse=True)
    def _own_folder(self, tmp_path, monkeypatch):            # never the user's settings and cache
        monkeypatch.setitem(self.env, "JXLGUI_DATA", str(tmp_path / "data"))

    def run(self, *a, **k):
        return subprocess.run([str(EXE), *map(str, a)], capture_output=True, text=True, env=self.env,
                              encoding="utf-8", timeout=120, **k)

    def test_it_holds_what_it_needs(self):
        top = EXE.parent
        for f in ("scripts/jxl_tiff_encoder.py", "scripts/jxl_photo_common.py", "tools/libjxl/cjxl.exe",
                  "tools/libjxl/butteraugli_main.exe", "tools/libjxl/ssimulacra2.exe",
                  "tools/exiftool/exiftool.exe", "tools/imagemagick/magick.exe", "_internal/gui/web/index.html",
                  "jxl-photo.exe.config", "jxl-photo-cui.exe", "tools/jxl-thumb/jxl_thumb.dll", "licenses/README.txt"):
            assert (top / f).is_file(), f
        assert len(toolkit.SCRIPTS) == 6 and {f.name for f in (top / "scripts").iterdir()} == set(toolkit.SCRIPTS)
        for n in toolkit.SCRIPTS:
            assert (top / "scripts" / n).read_bytes() == (ROOT / n).read_bytes().replace(b"\r\n", b"\n"), n
        web = lambda d: {f.relative_to(d).as_posix(): f.read_bytes() for f in d.rglob("*") if f.is_file()}
        assert web(top / "_internal" / "gui" / "web") == web(paths.WEB_DIR)          # every file of the page, whatever is added

    def test_the_scripts_answer_without_a_python(self):
        r = self.run(EXE.parent / "scripts" / "jxl_recompressor.py", "--version")
        assert r.returncode == 0 and r.stdout.strip()
        r = self.run("--child", "probe", EXE.parent / "scripts", input='{"op": "about"}\n')
        assert json.loads(r.stdout)["unsafe"] == []

    def test_no_other_script(self, tmp_path):
        f = tmp_path / "jxl_tiff_encoder.py"
        f.write_text("print('ran')", "utf-8")
        r = self.run(f)
        assert r.returncode == 2 and "ran" not in r.stdout
