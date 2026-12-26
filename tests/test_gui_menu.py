"""jxl-photo.exe answers the menu's commands as it did when it was the menu
(gui/menu.py, gui/console.py): what is a command and what a photo, who runs it,
and the menu's one question about small pictures in Explorer. The built programs
themselves are asked in test_gui_package.py."""
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("imagecodecs")

from gui import app, console, menu, paths, program, thumbs, toolkit  # noqa: E402


# --- a command or a photo ---------------------------------------------------------------------

@pytest.mark.parametrize("argv,yes", [
    ([], False),
    (["encode", "D:\\2024"], True), (["DECODE", "x"], True), (["recompress"], True), (["transcode", "--serve"], True),
    (["setup", "--json"], True), (["thumbnails"], True), (["--run-preset", "SRGB"], True), (["--run-preset=SRGB", "--dry-run"], True),
    (["--list-presets"], True), (["--help"], True), (["-h"], True), (["--version"], True), (["--recheck"], True),
    (["--something-new"], True),                     # the menu refuses it, as it always did; no window opens
    (["D:\\Fotos\\encode.tif"], False), (["D:\\Fotos\\encode"], False), (["encode.tif"], False), (["D:\\setup"], False),
    (["D:\\a.tif", "--run-preset"], False), (["--no-window", "x"], False), (["--child", "probe"], False), ([""], False),
    ([str(ROOT / "jxl_tiff_encoder.py"), "--version"], True), (["D:\\other\\jxl_tiff_encoder.py"], False)])
def test_only_the_first_word_counts(argv, yes):
    assert menu.asked(argv) is yes


@pytest.mark.parametrize("argv,by_window,who", [
    ([], False, "window"), (["D:\\Fotos\\encode.tif"], False, "window"), (["encode", "x"], False, "menu"), (["encode", "x"], True, "menu"),
    ([str(ROOT / "jxl_photo.py"), "--version"], False, "menu"), ([str(ROOT / "jxl_photo.py"), "--version"], True, "child"),
    (["D:\\kit\\jxl_photo.py"], False, "child"), (["--child", "probe"], False, "child")])
def test_who_answers(monkeypatch, argv, by_window, who):
    came = []
    monkeypatch.setattr(app, "main", lambda a: came.append("window"))
    monkeypatch.setattr(menu, "main", lambda a: came.append("menu"))
    monkeypatch.setattr(console, "ready", lambda: None)
    monkeypatch.setattr(console, "let_go", lambda: False)
    monkeypatch.setattr(program, "child", lambda a: came.append("child"))
    monkeypatch.setenv("JXLGUI_CHILD", "1") if by_window else monkeypatch.delenv("JXLGUI_CHILD", raising=False)
    program.main(argv)
    assert came == [who]


def test_the_words_are_those_of_the_scripts():
    import ast
    tree = ast.parse((ROOT / "jxl_photo.py").read_text("utf-8"))
    said = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "_BACKEND_COMMANDS")
    assert said == menu.SCRIPTS and set(menu.SCRIPTS.values()) < set(toolkit.SCRIPTS)


# --- what it runs ------------------------------------------------------------------------------------

@pytest.fixture
def ran(monkeypatch):
    """What would run, and with what."""
    out = []
    monkeypatch.setattr(menu, "set_up", lambda: None)
    monkeypatch.setattr(menu, "offer", lambda: out.append("offer"))
    monkeypatch.setattr(menu.runpy, "run_path", lambda s, run_name: out.append((Path(s).name, sys.argv[1:], run_name)))
    monkeypatch.setattr(sys, "argv", list(sys.argv))
    return out


@pytest.mark.parametrize("argv,script,args", [
    (["encode", "a", "--mode", "6"], "jxl_tiff_encoder.py", ["a", "--mode", "6"]), (["Transcode", "a"], "jxl_jpeg_transcoder.py", ["a"]),
    (["--run-preset", "X"], "jxl_photo.py", ["--run-preset", "X"]), (["setup", "--check"], "jxl_photo.py", ["setup", "--check"]),
    ([str(ROOT / "jxl_recompressor.py"), "z"], "jxl_recompressor.py", ["z"])])
def test_the_script_runs_here_as_its_own_program(ran, argv, script, args):
    assert menu.main(argv) == 0 and ran == [(script, args, "__main__")]


def test_from_the_sources_by_pythonw_the_scripts_get_the_console_python(ran, monkeypatch):
    """Else Windows opens a window for every tool they start."""
    w = Path(sys.executable).with_name("pythonw.exe")
    if not w.is_file():
        pytest.skip("no pythonw here")
    monkeypatch.setattr(sys, "executable", str(w))
    menu.main(["encode", "x"])
    assert Path(sys.executable).name.lower() == "python.exe"


def test_another_script_does_not_run(ran, tmp_path, capsys):
    f = tmp_path / "jxl_tiff_encoder.py"
    f.write_text("print('ran')", "utf-8")
    assert menu.main([str(f)]) == 1 and ran == [] and "not one of" in capsys.readouterr().err


@pytest.mark.parametrize("end,code,says", [(SystemExit(3), 3, ""), (SystemExit(None), 0, ""), (SystemExit("a sentence"), 1, "a sentence"),
                                           (KeyboardInterrupt(), 130, ""), (ValueError("broken"), 1, "broken")])
def test_the_exit_code_and_never_a_box(ran, monkeypatch, capsys, end, code, says):
    def run(*a, **k):
        raise end
    monkeypatch.setattr(menu.runpy, "run_path", run)
    assert menu.main(["encode"]) == code and says in capsys.readouterr().err


def test_tools_and_logs(monkeypatch, tmp_path):
    for n in ("libjxl", "exiftool", "imagemagick"):
        (tmp_path / "tools" / n).mkdir(parents=True)
    for k, v in {"PATH": "C:\\mine", "LOCALAPPDATA": str(tmp_path / "local")}.items():
        monkeypatch.setenv(k, v)
    for k in ("MAGICK_HOME", "JXLPHOTO_LOG_DIR"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(paths, "TOOLS_DIR", tmp_path / "tools")
    monkeypatch.setattr(paths, "_dirs", None)
    menu.set_up()
    first = os.environ["PATH"].split(os.pathsep)
    assert [Path(p).name for p in first[:3]] == ["libjxl", "exiftool", "imagemagick"] and first[-1] == "C:\\mine"
    assert os.environ["MAGICK_HOME"] == str(tmp_path / "tools" / "imagemagick") and os.environ["JXLPHOTO_LOG_DIR"] == str(tmp_path / "local" / "jxl-photo" / "Logs")
    monkeypatch.setenv("JXLPHOTO_LOG_DIR", "E:\\theirs")
    menu.set_up()
    assert os.environ["JXLPHOTO_LOG_DIR"] == "E:\\theirs"          # photo-backup names one for each photo


# --- a TMP of 261 characters or more hangs every program ----------------------------------------------------------

def test_a_long_tmp(ran, monkeypatch, capsys):
    monkeypatch.setattr(menu, "thumbnails", lambda a: ran.append(a) or 0)
    monkeypatch.setenv("TMP", "C:\\" + "x" * 300)                    # the scripts' own rule
    assert menu.main(["thumbnails", "install"]) == 2 and ran == [] and "TMP" in capsys.readouterr().out
    assert menu.main(["thumbnails", "status"]) == 0 and ran.pop() == ["status"]
    assert menu.main([]) == 0 and ran == [("jxl_photo.py", [], "__main__")]          # no question first: the menu says why
    del ran[:]
    monkeypatch.setenv("TMP", "C:\\short")
    assert menu.main([]) == 0 and ran[0] == "offer"


# --- the question about small pictures -----------------------------------------------------------------------------

@pytest.fixture
def explorer(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.delenv("JXLPHOTO_THUMBNAIL_TIP", raising=False)
    installed = []
    monkeypatch.setattr(menu, "_install", lambda: installed.append(1) or 0)
    monkeypatch.setattr(thumbs, "bundled", lambda: tmp_path / "new.dll")
    monkeypatch.setattr(thumbs, "_register", lambda *a: pytest.fail("the real registry"))

    def now(handler=None, tty=True, answers=(), versions=((0, 2, 3), (0, 2, 3))):
        monkeypatch.setattr(thumbs, "handler", lambda: handler)
        monkeypatch.setattr(thumbs, "version", lambda f: versions[Path(f).name == "new.dll"])
        inp, it, asked = io.StringIO(), iter(answers), []
        inp.isatty = lambda: tty
        monkeypatch.setattr(sys, "stdin", inp)

        def answer(q):
            asked.append(q)
            a = next(it)
            if a is EOFError:
                raise EOFError
            return a
        monkeypatch.setattr("builtins.input", answer)
        menu.offer()
        return len(asked), len(installed)
    now.said = lambda: paths.read_json(tmp_path / "local" / "jxl-photo" / "exe.json")
    return now


def test_asked_once_and_a_no_stays(explorer):
    assert explorer(answers=["n"]) == (1, 0) and explorer.said() == {"thumbnail_offer_answered": True}
    assert f"{paths.MENU}.exe thumbnails install" in os.environ["JXLPHOTO_THUMBNAIL_TIP"]
    assert explorer() == (0, 0)


def test_a_yes(explorer):
    assert explorer(answers=["y"]) == (1, 1) and "JXLPHOTO_THUMBNAIL_TIP" not in os.environ


def test_windows_own_gets_the_question_another_program_does_not(explorer, capsys):
    assert explorer(handler=OTHER) == (0, 0) and explorer(handler=thumbs.MINE) == (0, 0)
    assert explorer(handler=thumbs.WINDOWS, answers=["y"]) == (1, 1) and "Microsoft's JPEG XL extension" in capsys.readouterr().out
    assert explorer(handler=thumbs.WINDOWS) == (0, 1)


OTHER = "{12345678-1234-1234-1234-123456789ABC}"


def test_nobody_there_is_no_answer(explorer):
    assert explorer(tty=False) == (0, 0) and explorer(answers=[EOFError]) == (1, 0) and explorer.said() == {}


def test_a_newer_one_once_for_each_version(explorer):
    old = lambda new, *a: explorer(handler=thumbs.MINE, answers=a, versions=((0, 1, 1), new))
    assert old((0, 2, 0), "") == (1, 1) and old((0, 2, 0)) == (0, 1) and old((0, 3, 0), "n") == (1, 1)
    for mine in ((0, 3, 0), (0, 4, 0), None):
        assert explorer(handler=thumbs.MINE, versions=(mine, (0, 3, 0))) == (0, 1)


@pytest.mark.parametrize("handler,word", [(None, "no thumbnail handler"), (thumbs.MINE, "uses jxl-thumb"), (thumbs.WINDOWS, "Windows' own"), (OTHER, OTHER)])
def test_status(monkeypatch, capsys, handler, word):
    monkeypatch.setattr(thumbs, "handler", lambda: handler)
    assert menu.thumbnails([]) == menu.thumbnails(["status"]) == 0 and word in capsys.readouterr().out
    assert menu.thumbnails(["what"]) == 2


# --- without a console -----------------------------------------------------------------------------------------------

@pytest.mark.skipif(os.name != "nt", reason="Windows")
def test_children_keep_their_streams_and_open_no_window(tmp_path):
    """Nobody named the child's streams: they are named for it, or its words would be lost."""
    code = ("import subprocess, sys; sys.path.insert(0, sys.argv[1]); from gui import console; seen = []; real = subprocess.Popen.__init__\n"
            "def spy(self, *a, **k): seen.append((k.get('creationflags', 0), k.get('stdout'))); real(self, *a, **k)\n"
            "subprocess.Popen.__init__ = spy; console.quiet(); sys.stdout.flush()\n"
            "subprocess.run(['cmd', '/c', 'echo', 'heard']); subprocess.run(['cmd', '/c', 'exit'], creationflags=subprocess.CREATE_NEW_CONSOLE | 0x08000000 * 0, stdin=subprocess.DEVNULL, startupinfo=subprocess.STARTUPINFO(dwFlags=1, wShowWindow=0))\n"
            "print(seen)")
    r = subprocess.run([sys.executable, "-c", code, str(ROOT)], capture_output=True, text=True)
    assert r.stdout.split("\n")[0] == "heard" and f"[({subprocess.CREATE_NO_WINDOW}, 1), ({subprocess.CREATE_NEW_CONSOLE}, None)]" in r.stdout, r


START = ROOT / "jxl_photo_gui.pyw"


def started(code, *argv):
    """The program's own starting file, with something put in the place of what it calls."""
    return subprocess.run([sys.executable, "-c", f"import runpy, sys; sys.path.insert(0, r'{ROOT}'); sys.argv = ['x', *{list(argv)!r}]; import gui.program\n{code}\nrunpy.run_path(r'{START}', run_name='__main__')"],
                          capture_output=True, text=True, timeout=60)


BOX = "import ctypes; ctypes.windll.user32.MessageBoxW = lambda *a: print('A BOX')\n"


@pytest.mark.skipif(os.name != "nt", reason="Windows")
@pytest.mark.parametrize("raises,argv,code,box", [
    ("KeyboardInterrupt", ["encode"], 130, False), ("KeyboardInterrupt", [], 130, False),            # caught by nobody it would be PyInstaller's box
    ("ImportError('x')", ["--run-preset", "A"], 1, False), ("ValueError('x')", ["encode", "D:\\"], 1, False),
    ("ImportError('x')", [], 1, True), ("ValueError('x')", [str(ROOT)], 1, True)])                    # the window: somebody is there
def test_no_box_for_a_command(raises, argv, code, box):
    r = started(BOX + f"def bad(): raise {raises}\ngui.program.main = bad", *argv)
    assert r.returncode == code and ("A BOX" in r.stdout) is box, r


@pytest.mark.skipif(os.name != "nt", reason="Windows")
@pytest.mark.parametrize("raises", ["pass", "raise SystemExit(130)", "raise KeyboardInterrupt"])
def test_a_press_on_the_way_out_changes_nothing(raises):
    """After the command: the handler of the script, or Python's own, is no longer asked."""
    r = started("import atexit, signal\nfrom gui import menu\n"
                f"def ran(argv): {raises}\nmenu._run = lambda argv: ran(argv) or 0\n"
                "atexit.register(lambda: (signal.raise_signal(signal.SIGINT), print('cleaned up')))", "encode")
    assert r.stdout.strip() == "cleaned up" and r.returncode == (0 if raises == "pass" else 130) and "Traceback" not in r.stderr, r


# --- the window and its console ------------------------------------------------------------------------

class Windows:
    """The three calls let_go() makes, for a computer that is not this one."""

    def __init__(self, *there):
        self.there, self.freed = there, 0

    def GetConsoleProcessList(self, some, n):
        for i, pid in enumerate(self.there[:n]):
            some[i] = pid
        return len(self.there)

    def FreeConsole(self):
        self.freed += 1

    def GetStdHandle(self, n):
        return None

    def GetConsoleMode(self, h, mode):
        return 0


@pytest.mark.parametrize("there", [
    (),                                              # Windows 11 24H2 and later: the wish was granted
    (os.getpid(),),                                  # before that: Windows opened one for this program alone
    (os.getpid(), 4711), (4711, 4712, os.getpid())])                     # a prompt or a .bat is in it
def test_the_window_leaves_its_console(there):
    k = Windows(*there)
    assert console.let_go(k) is bool(there) and k.freed == bool(there)


def test_nobodys_console_is_hidden_or_closed():
    """Leaving is all the window may do: the prompt and whoever else is in it keep it."""
    text = "".join(f.read_text("utf-8") for f in [*(ROOT / "gui").glob("*.py"), ROOT / "jxl_photo_gui.pyw", *(ROOT / "gui" / "package").glob("*.spec")])
    assert text.count("FreeConsole()") == 1 and not any(x in text for x in ("GetConsoleWindow", "hide_console=", "CloseWindow(", "ShowWindow("))


@pytest.mark.skipif(os.name != "nt", reason="Windows")
@pytest.mark.parametrize("beside", [False, True])
def test_the_window_and_a_real_console(tmp_path, beside):
    """Python itself gets a console from every Windows. The window's start leaves it, and
    the program that started it goes on in it and can write there."""
    out = tmp_path / "said.txt"
    # Files opened afterwards, and words said meanwhile: each has to stay where it belongs.
    code = (f"import msvcrt, sys; sys.path.insert(0, r'{ROOT}')\nfrom gui import app, console, program\nwas = console.users()\n"
            f"def main(a):\n    more = [open(r'{tmp_path}\\%d' % i, 'w+') for i in range(6)]\n    print('x', flush=True); print('y', file=sys.stderr)\n"
            f"    apart = len(set(msvcrt.get_osfhandle(f.fileno()) for f in [*more, sys.stdin, sys.stdout, sys.stderr])) == 9 and all(console._k().GetFileType(msvcrt.get_osfhandle(i)) for i in range(3))\n"
            f"    open(r'{out}', 'w').write(repr((was, console.users(), apart, [f.read() for f in more] == [''] * 6)))\n"
            "app.main = main\nprogram.main([])")
    cmd = [getattr(sys, "_base_executable", sys.executable), "-c", code]
    if beside:
        cmd = [cmd[0], "-c", f"import subprocess, sys; sys.path.insert(0, r'{ROOT}'); from gui import console; subprocess.run({cmd!r}); print('still here', flush=True); open(r'{tmp_path / 'caller.txt'}', 'w').write(str(console.users()))"]
    subprocess.run(cmd, creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=subprocess.STARTUPINFO(dwFlags=1, wShowWindow=0), timeout=60)
    assert out.read_text() == f"({1 + beside}, 0, True, True)"
    assert not beside or (tmp_path / "caller.txt").read_text() == "1"


# --- nobody listens any more -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("dead", ["out", "err", "both", "neither"])
@pytest.mark.parametrize("code", [0, 1, 7])
def test_the_exit_code_survives_a_reader_who_is_gone(tmp_path, dead, code):
    """And what the scripts want done at their end is done."""
    mark = tmp_path / "cleaned"
    prog = (f"import atexit, sys; sys.path.insert(0, r'{ROOT}'); from gui import console\nsys.stdin.readline()\natexit.register(lambda: open(r'{mark}', 'w').close())\n"
            f"try: sys.stdout.write('x' * 100)\nexcept OSError: pass\ntry: 1 / 0\nexcept Exception: console.say_error()\nconsole.say('more')\nconsole.end({code})")
    p = subprocess.Popen([sys.executable, "-c", prog], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        if dead in ("out", "both"):
            p.stdout.close()
        if dead in ("err", "both"):
            p.stderr.close()
        p.stdin.write(b"go\n")
        p.stdin.close()
        assert p.wait(30) == code and mark.exists()
        if dead in ("out", "neither"):
            assert b"ZeroDivisionError" in p.stderr.read()
    finally:
        p.kill()
        for f in (p.stdout, p.stderr):
            f.close()
