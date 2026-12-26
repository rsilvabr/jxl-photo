"""Small pictures of JXLs in Explorer (gui/thumbs.py): every state, on and off. The
user's own registration and its folder are read before and after, and never touched."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

if os.name != "nt":
    pytest.skip("Windows only", allow_module_level=True)
import winreg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("imagecodecs")

from gui import calls, paths, programs, server, shell, thumbs  # noqa: E402

REAL = [("HKCU", r"Software\Classes\.jxl"), ("HKCU", rf"Software\Classes\CLSID\{thumbs.MINE}"), ("HKCU", r"Software\Classes\SystemFileAssociations\.jxl"),
        ("HKLM", r"Software\Classes\.jxl"), ("HKLM", r"Software\Classes\SystemFileAssociations\.jxl")]


def tree(hive, key):
    """All below a key, as text; None when it is not there."""
    try:
        k = winreg.OpenKey(getattr(winreg, {"HKCU": "HKEY_CURRENT_USER", "HKLM": "HKEY_LOCAL_MACHINE"}[hive]), key)
    except FileNotFoundError:
        return None
    with k:
        subs, values, _ = winreg.QueryInfoKey(k)
        return {"": [winreg.EnumValue(k, i) for i in range(values)], **{n: tree(hive, key + "\\" + n) for n in [winreg.EnumKey(k, i) for i in range(subs)]}}


def real():
    return [tree(*x) for x in REAL]


@pytest.fixture(scope="module", autouse=True)
def nothing_real_changes():
    before = real()
    yield
    assert real() == before


CLASSES = "Software\\Classes\\"
MINE_FILE = rf"CLSID\{thumbs.MINE}\InprocServer32"


@pytest.fixture
def key(tmp_path, monkeypatch):
    """Explorer's entries in a dict: the suite writes no registry (conftest.py). With
    the real one, and the real file, it is gui/dev/try_thumbs.py, by hand."""
    reg = {}
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.delenv(thumbs.ENV, raising=False)
    f = tmp_path / "tools" / "jxl-thumb" / thumbs.FILE
    f.parent.mkdir(parents=True)
    f.write_bytes(b"MZ" + b"new" * 99)
    monkeypatch.setattr(paths, "TOOLS_DIR", tmp_path / "tools")
    monkeypatch.setattr(thumbs, "_value", lambda hive, sub: reg.get(sub[len(CLASSES):], "") if hive == winreg.HKEY_CURRENT_USER else "")

    def register(dll, on):
        assert dll.is_file()
        if on:
            reg.update({MINE_FILE: str(dll), thumbs.WHERE[0]: thumbs.MINE})
        else:
            reg.pop(MINE_FILE, None)
            if reg.get(thumbs.WHERE[0]) == thumbs.MINE:
                del reg[thumbs.WHERE[0]]
        return 0
    monkeypatch.setattr(thumbs, "_register", register)
    monkeypatch.setattr(thumbs, "version", lambda f: (0, 1, 9) if Path(f).read_bytes().endswith(b"old") else (0, 2, 3))
    return reg


OTHER = "{12345678-1234-1234-1234-123456789ABC}"


@pytest.mark.parametrize("entries,file,state", [
    ([], False, "off"),
    ([(0, thumbs.MINE)], True, "on"),
    ([(0, thumbs.MINE.lower())], True, "on"),
    ([(1, thumbs.MINE)], True, "on"),
    ([(0, thumbs.MINE)], False, "off"),              # registered, and its file is gone: Explorer shows nothing
    ([(0, thumbs.WINDOWS)], False, "windows"),
    ([(1, thumbs.WINDOWS)], False, "windows"),
    ([(0, OTHER)], False, "other"),
    ([(0, OTHER), (1, thumbs.WINDOWS)], False, "other"),
    ([(0, "")], False, "off")])
def test_each_state(key, tmp_path, entries, file, state):
    f = tmp_path / "x.dll"
    if file:
        f.write_bytes(b"MZ")
    for n, v in entries:
        key[thumbs.WHERE[n]] = v
    key[MINE_FILE] = str(f)
    assert thumbs.state()["state"] == state


def test_not_knowing_is_a_state_of_its_own(key, monkeypatch):
    def no(*a):
        raise PermissionError(5, "Access is denied")
    monkeypatch.setattr(thumbs, "_value", no)
    monkeypatch.setattr(thumbs, "_register", lambda *a: pytest.fail("something was changed"))
    assert thumbs.state()["state"] == "unknown"
    for do in ("on", "off"):
        with pytest.raises(calls.Problem) as e:
            thumbs.call_thumbs(None, {"do": do})
        assert e.value.key == "thumbs.changed"


def test_on_and_off_and_on_again(key, tmp_path):
    here = tmp_path / "local" / "jxl-thumb"
    assert thumbs.call_thumbs(None, {"do": "on"})["thumbs"] == {"state": "on", "older": False}
    assert thumbs.loaded() == here / thumbs.FILE and [f.name for f in here.iterdir()] == [thumbs.FILE]
    assert (here / thumbs.FILE).read_bytes() == thumbs.bundled().read_bytes()
    thumbs.install()                                 # once more changes nothing
    assert [f.name for f in here.iterdir()] == [thumbs.FILE]
    assert thumbs.call_thumbs(None, {"do": "off"})["thumbs"] == {"state": "off", "older": False}
    assert not here.exists() and thumbs.handler() is None and not key
    thumbs.install()
    assert thumbs.state()["state"] == "on"


def test_explorer_holds_the_file(key, tmp_path, monkeypatch):
    """It is loaded: neither written over nor deleted, but renamed, as often as it takes in one window."""
    here, held, unlink = tmp_path / "local" / "jxl-thumb", set(), Path.unlink

    def refuse(self, missing_ok=False):
        if self.exists() and self.stat().st_ino in held:
            raise PermissionError(5, "Access is denied")
        unlink(self, missing_ok)
    monkeypatch.setattr(Path, "unlink", refuse)
    monkeypatch.setattr("time.time_ns", lambda: 7)                    # (quicker than the clock goes on: seen on a fast computer)
    for n in range(1, 4):
        thumbs.install()
        held.add((here / thumbs.FILE).stat().st_ino)
        assert thumbs.remove() is True and thumbs.state()["state"] == "off"
        assert not (here / thumbs.FILE).exists() and len(list(here.iterdir())) == n
    held.clear()
    thumbs.install()
    assert [f.name for f in here.iterdir()] == [thumbs.FILE]          # what was held is cleared by the next time


def test_what_was_there_before_comes_back(key):
    key[thumbs.WHERE[1]] = thumbs.WINDOWS
    assert thumbs.state()["state"] == "windows"
    thumbs.call_thumbs(None, {"do": "on"})
    assert thumbs.state()["state"] == "on"
    thumbs.call_thumbs(None, {"do": "off"})
    assert thumbs.state()["state"] == "windows"


def test_an_older_one_is_known_and_replaced(key, tmp_path):
    here = tmp_path / "local" / "jxl-thumb" / thumbs.FILE
    thumbs.install()
    here.write_bytes(b"MZ old")
    assert thumbs.state() == {"state": "on", "older": True}
    thumbs.call_thumbs(None, {"do": "on"})
    assert thumbs.state() == {"state": "on", "older": False} and here.read_bytes() == thumbs.bundled().read_bytes()


def test_the_old_one_stays_when_the_new_can_not_be_written(key, tmp_path, monkeypatch):
    thumbs.install()
    here = tmp_path / "local" / "jxl-thumb" / thumbs.FILE
    here.write_bytes(b"MZ old")

    def full(*a):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(thumbs.shutil, "copyfile", full)
    with pytest.raises(thumbs.Failed):
        thumbs.call_thumbs(None, {"do": "on"})
    assert here.read_bytes() == b"MZ old" and thumbs.state()["state"] == "on"


def test_another_program_is_left_alone(key, monkeypatch):
    key[thumbs.WHERE[0]] = OTHER
    monkeypatch.setattr(thumbs, "_register", lambda *a: pytest.fail("something was changed"))
    for do in ("on", "off"):
        with pytest.raises(calls.Problem):
            thumbs.call_thumbs(None, {"do": do})
    assert thumbs.handler() == OTHER and not thumbs.place().exists()


@pytest.mark.parametrize("code", [0, 5])
def test_done_is_only_said_when_it_is(key, monkeypatch, code):
    """regsvr32 says no, or yes with nothing in the registry afterwards."""
    monkeypatch.setattr(thumbs, "_register", lambda *a: code)
    with pytest.raises(thumbs.Failed) as e:
        thumbs.call_thumbs(None, {"do": "on"})
    assert e.value.key == "thumbs.failed"


def test_the_file_is_missing(key, monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "TOOLS_DIR", tmp_path / "none")
    assert thumbs.view() is None
    with pytest.raises(thumbs.Failed) as e:
        thumbs.install()
    assert e.value.key == "thumbs.missing"
    monkeypatch.setattr(paths, "TOOLS_DIR", None)
    assert thumbs.view() is None


@pytest.mark.parametrize("root,data", [("", True), ("Software", True), ("Software\\Classes", True), (thumbs.TESTS, True), (thumbs.TESTS + "x", False)])
def test_a_wrong_key_never_means_the_real_one(monkeypatch, tmp_path, root, data):
    monkeypatch.setenv(thumbs.ENV, root)
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path)) if data else monkeypatch.delenv("JXLGUI_DATA", raising=False)
    f = tmp_path / "tools" / "jxl-thumb" / thumbs.FILE
    f.parent.mkdir(parents=True)
    f.write_bytes(b"MZ")
    monkeypatch.setattr(paths, "TOOLS_DIR", tmp_path / "tools")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("something was started"))
    for f in (thumbs.place, thumbs.handler, thumbs.install, thumbs.remove):
        with pytest.raises(RuntimeError):
            f()


def test_the_real_way_is_windows_own_program(monkeypatch):
    """What runs for a user, without running it: no administrator, no batch file."""
    ran = []
    monkeypatch.delenv(thumbs.ENV, raising=False)
    monkeypatch.setattr(subprocess, "run", lambda cmd, **k: ran.append((cmd, k)) or subprocess.CompletedProcess(cmd, 0))
    f = Path(r"C:\Users\a b\AppData\Local\jxl-thumb\jxl_thumb.dll")
    assert thumbs._register(f, True) == thumbs._register(f, False) == 0
    exe = os.path.join(os.environ["SystemRoot"], "System32", "regsvr32.exe")
    assert [c for c, _ in ran] == [[exe, "/s", str(f)], [exe, "/s", "/u", str(f)]] and ran[0][1]["env"]["TMP"] == str(f.parent)


def test_not_beside_a_run():
    assert server.App.CALLS["thumbs"].beside is False


def test_programs_hands_it_to_the_page(key, monkeypatch):
    key[thumbs.WHERE[0]] = thumbs.WINDOWS
    monkeypatch.setattr(programs, "thumbs", thumbs)
    assert thumbs.view() == {"state": "windows", "older": False}
