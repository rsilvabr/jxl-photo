#!/usr/bin/env python3
"""The last minors before v2.31.3 (#1143): the setup in a folder that refuses
writes, a list of programs with something else where a program's name belongs, an
account whose user folder is empty or has no drive, and the tools folder a
refused archive left behind empty.

The refused folders are real ones (an access rule of the test's own, taken away
at its end), and every call that could hang runs in a process with a limit:
before Python 3.13 tempfile.mkstemp and mkdtemp try again without end there."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_programs_r131_get import SMALL, add, tools, zipped  # noqa: E402,F401
from test_programs_r131_json import _env  # noqa: E402
from test_programs_r131_run import FOLDERS, SCRIPTS, World, one_line  # noqa: E402
from test_programs_r131_setup import pf, said  # noqa: E402,F401
from test_setup_tools import WINDOWS, all_tools, env, wp  # noqa: E402,F401

c = wp._common
pytestmark = pytest.mark.skipif(not WINDOWS, reason="Windows' access rules and PATH model")
LIMIT = 25          # seconds: each of these takes one or two


class refused:
    """A folder where nobody may make a file ("WD") or a folder ("AD")."""

    def __init__(self, folder, rights="WD,AD"):
        self.folder, self.rights = str(folder), rights

    def _icacls(self, *a):
        subprocess.run(["icacls", self.folder, *a], check=True, capture_output=True,
                       stdin=subprocess.DEVNULL)

    def __enter__(self):
        self._icacls("/deny", f"*S-1-1-0:({self.rights})")

    def __exit__(self, *_):
        self._icacls("/remove:d", "*S-1-1-0")


def script(tmp_path, code, *args, **env_more):
    """`code` in a process of its own, with jxl_photo as `wp`: its lines."""
    e, _file = _env(tmp_path, **env_more)
    e["JXLPHOTO_PROGRAMS"] = env_more.get("JXLPHOTO_PROGRAMS", "")
    e["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1])\n"
                        "import jxl_photo as wp\nfrom pathlib import Path\n" + code,
                        str(SCRIPTS), *map(str, args)], env=e, capture_output=True, text=True,
                       encoding="utf-8", timeout=LIMIT)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout.splitlines()


# --- A folder that refuses writes ----------------------------------------------------

@pytest.mark.parametrize("rights", ["WD,AD", "AD"], ids=["nothing", "files-only"])
def test_an_archive_into_a_refused_folder_is_an_error_at_once(tmp_path, rights):
    """"files only": the archive's own copy goes in, the folder to unpack it does
    not."""
    base = tmp_path / "tools [1]"
    base.mkdir()
    mine = tmp_path / "手元.zip"
    mine.write_bytes(zipped(SMALL))
    e, file = _env(tmp_path)
    with refused(base, rights):
        r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_photo.py"), "setup", "--json",
                            "--do", "add", "--program", "libjxl", "--value", str(mine),
                            "--tools-dir", str(base)], env=e, input=b'{"answer": true}\n' * 3,
                           capture_output=True, timeout=LIMIT)
    lines = [json.loads(x) for x in r.stdout.splitlines()]
    assert lines[-1] == {"done": True, "changed": False}, lines
    warned = [x["say"] for x in lines if x.get("kind") == "warning"]
    want = "Permission denied" if "WD" in rights else "Installing failed"
    assert any(want in x and base.name in x for x in warned), lines
    assert not list(base.iterdir()) and not file.exists() and mine.is_file()


def test_a_download_into_a_refused_folder_is_an_error_at_once(tmp_path):
    base = tmp_path / "tools"
    base.mkdir()
    code = ("import io\n"
            "class R(io.BytesIO):\n    headers = {'Content-Length': '3'}\n"
            "out = {}\n"
            "got = wp._download_tested('libjxl', Path(sys.argv[2]), wp.PlainUI(),\n"
            "                          opener=lambda *a, **k: R(b'abc'), outcome=out, ask=False)\n"
            "print(got, out)\n")
    with refused(base):
        lines = script(tmp_path, code, base)
    assert lines[-1] == "None {'failed': True}" and "Permission denied" in "".join(lines), lines
    assert not list(base.iterdir())


def test_the_list_in_a_refused_folder_is_an_error_and_lets_the_lock_go(tmp_path):
    """The same process writes it afterwards, so nothing holds the lock."""
    folder, temp = tmp_path / "Program Files [1]", tmp_path / "temp"
    folder.mkdir()
    temp.mkdir()
    file = folder / ".jxl_photo_programs.json"
    code = ("import subprocess\n"
            "def write():\n"
            "    p = wp._programs_now()\n"
            "    print(repr(wp._write_programs_file(p, dict(p.data))),\n"
            "          len(list(Path(sys.argv[3]).glob('*.lock'))))\n"
            "write()\n"
            "subprocess.run(['icacls', sys.argv[2], '/remove:d', '*S-1-1-0'], check=True,\n"
            "               capture_output=True)\n"
            "write()\n")
    data = json.dumps({"schema": 1, "programs": [], "use": {}})
    file.write_text(data, encoding="utf-8")
    with refused(folder):
        lines = script(tmp_path, code, folder, temp, JXLPHOTO_PROGRAMS=str(file),
                       TEMP=str(temp), TMP=str(temp))
    assert "Permission denied" in lines[0] and lines[1] == "'' 0", lines
    assert json.loads(file.read_text(encoding="utf-8")) == json.loads(data)
    assert [p.name for p in folder.iterdir()] == [file.name]


def test_the_settings_file_in_a_refused_folder_is_an_error_at_once(tmp_path):
    folder = tmp_path / "scripts"
    folder.mkdir()
    code = ("try:\n    wp._write_overlay_file(Path(sys.argv[2]) / 'x.json', {'a': 1})\n"
            "except PermissionError as e:\n    print('refused', e)\n")
    with refused(folder):
        assert script(tmp_path, code, folder)[-1].startswith("refused")
    script(tmp_path, code, folder)
    assert json.loads((folder / "x.json").read_text(encoding="utf-8")) == {"a": 1}
    assert [p.name for p in folder.iterdir()] == ["x.json"]


# --- A list of programs that is not one -------------------------------------------------

@pytest.mark.parametrize("name", [["libjxl"], {"a": 1}, None, 5, True], ids=str)
def test_an_entry_whose_program_is_no_name(name):
    raw = json.dumps({"schema": 1, "use": {}, "programs": [
        {"program": name, "version": "0.13.0", "folder": "C:\\x"}]}).encode()
    with pytest.raises(ValueError, match="without its program"):
        c._programs_data(raw)


def test_such_a_list_stops_a_run_and_the_setup_offers_a_new_one(tmp_path):
    w = World(tmp_path / FOLDERS[0])
    bad = {"schema": 1, "use": {}, "programs": [
        {"program": ["libjxl"], "version": "0.13.0", "folder": "C:\\x"}]}
    w.file.write_text(json.dumps(bad), encoding="utf-8")
    one_line(w.encode(), "cannot be used", "without its program")
    w.nothing_started()
    r = w.run("jxl_photo.py", "setup", "--json")
    got = json.loads(r.stdout)
    assert r.returncode == 0 and "without its program" in got["file_problem"], r.said
    r = w.run("jxl_photo.py", "setup", "--json", "--do", "as-it-comes", "--program", "masters",
              stdin='{"answer": true}\n')
    assert r.returncode == 0 and '"setup.new_list"' in r.stdout, r.said
    assert json.loads(w.file.read_text(encoding="utf-8"))["programs"] == []
    assert json.loads(w.file.with_name(w.file.name + ".bak").read_text(encoding="utf-8")) == bad


# --- An account whose user folder is no whole path ---------------------------------------

@pytest.mark.parametrize("home", ["", "\\Users\\nobody", "nobody"])
def test_a_user_folder_that_is_no_whole_path_has_chosen_nothing(tmp_path, home):
    """As v2.31.2 ran. A choice that a relative path would lead to is not read."""
    w = World(tmp_path / FOLDERS[0])
    w.choose(masters=w.root / "gone", _file=w.cwd / ".jxl_photo_programs.json")
    r = w.encode(env={"USERPROFILE": home, "APPDATA": w.root / "appdata"})
    assert r.returncode == 0 and w.made() and "JXLPHOTO_PROGRAMS" not in r.said, r.said


def test_the_setup_says_why_nothing_can_be_chosen_there(env, monkeypatch, capsys):  # noqa: F811
    from test_setup_tools import RecordingUI
    monkeypatch.delenv("JXLPHOTO_PROGRAMS")
    monkeypatch.setenv("USERPROFILE", "")
    monkeypatch.setattr(wp, "SCRIPT_DIR", env.root / "scripts")
    ui = RecordingUI({})
    assert not wp._programs_usable(ui, wp._programs_now())
    assert "no user folder" in said(ui) and "is set and empty" not in said(ui)


# --- The tools folder of an archive that was not used -------------------------------------

@pytest.mark.parametrize("data,more", [
    (b"<html>", {}), (zipped(SMALL), {"setup.unknown_archive": None})],
    ids=["refused", "not-answered"])
def test_no_empty_tools_folder_stays_behind(env, pf, tools, tmp_path, data, more):  # noqa: F811
    mine = tmp_path / "x.zip"
    mine.write_bytes(data)
    deep = tools / "a" / "b"
    add(env, mine, deep, more)
    assert not tools.exists() and mine.read_bytes() == data
    # One that was there stays, empty or not; and only the new part goes.
    tools.mkdir()
    add(env, mine, deep, more)
    assert tools.is_dir() and not list(tools.iterdir())
    add(env, mine, tools, more)
    assert tools.is_dir() and not list(tools.iterdir())


def test_a_download_that_fails_leaves_no_empty_folder(env, pf, tools):  # noqa: F811
    from test_programs_r131_get import session
    import io

    class Half(io.BytesIO):
        headers = {"Content-Length": "30"}
    env.set_path(user=list(all_tools(env.root)))
    ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "d", "setup.download": True,
                       "setup.failed": "0"}, tools, opener=lambda *a, **k: Half(b"abc"))
    assert "incomplete: 3 of 30 bytes" in said(ui) and not tools.exists()


def test_the_door_leaves_none_either(tmp_path):
    e, _file = _env(tmp_path)
    mine, base = tmp_path / "x.zip", tmp_path / "new" / "tools"
    mine.write_bytes(zipped(SMALL))
    r = subprocess.run([sys.executable, str(SCRIPTS / "jxl_photo.py"), "setup", "--json", "--do",
                        "add", "--program", "libjxl", "--value", str(mine), "--tools-dir",
                        str(base)], env=e, input=b"", capture_output=True, timeout=LIMIT)
    assert json.loads(r.stdout.splitlines()[-1]) == {"done": True, "changed": False}
    assert not base.parent.exists() and os.path.isfile(mine)
