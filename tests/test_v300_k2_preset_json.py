#!/usr/bin/env python3
"""3.0.0-dev2 (K2): `jxl_photo.py preset --json`, by which jxl-photo's window makes
and forgets a preset and moves the work folder, without the menu.

The presets file is the most precious text of its owner: whatever is asked, and
wherever the program is killed, it is the old file or the new one, whole, and a
file that cannot be read or that a newer version wrote is never touched. The
command has no word for deleting, moving, overwriting, an option of the scripts
or a check turned off.

Every test has its own user folder, and the scripts are a copy: the real presets
and settings of whoever runs this are never looked at. Most tests ask the copy's
wizard in this process (a start of its own takes a second); the first preset, the
kills, two at a time and the real photos are runs of the program.
"""
import csv
import importlib
import io
import json
import os
import py_compile
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from _kept_bytecode import RUN
from _r128_helpers import HOSTILE, SCRIPTS, needs_tools
from _r130_helpers import holds, write_jpeg, write_tiff

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_v2313_last_minors import refused as _refuses_writes  # noqa: E402

NAMES = ("jxl_photo", "jxl_photo_common", "jxl_tiff_encoder", "jxl_tiff_decoder",
         "jxl_recompressor", "jxl_jpeg_transcoder")
CONFIG, SETTINGS = ".jxl_tools_config.json", ".jxl_script_settings.json"
# A preset as the owner has it: a staging folder of its own, Japanese, all by hand.
MINE = {"last_input_dir": "D:\\写真", "last_output_mode": "7", "last_origin_format": "tiff",
        "last_dest_format": "jxl", "last_conversion_type": "jxl_tiff_encoder",
        "last_staging": "E:\\old staging", "last_mode_config": {"export_subfolder": "TIFF16"},
        "saved_at": "2026-01-01 10:00"}


class Kit:
    def __init__(self, tmp, app, monkeypatch, capsys):
        self.tmp, self.app, self.w = tmp, app.folder, app.modules["jxl_photo"]
        self.mp, self.capsys, self.real = monkeypatch, capsys, False
        self.home = tmp / "home 家"
        self.home.mkdir()
        self.config, self.settings = self.home / CONFIG, self.home / SETTINGS
        self.lib = tmp / HOSTILE
        self.lib.mkdir()
        self.src = self.lib / "Travel"
        self.src.mkdir()
        self.env = {**os.environ, "USERPROFILE": str(self.home), "HOME": str(self.home),
                    "JXLPHOTO_LOG_DIR": str(tmp / "logs"), "APPDATA": str(tmp / "appdata"),
                    "PYTHONIOENCODING": "utf-8", "JXLPHOTO_NO_UPDATE_CHECK": "1"}
        self.env.pop("JXLPHOTO_SETTINGS", None)
        for k in ("USERPROFILE", "HOME"):
            monkeypatch.setenv(k, str(self.home))
        monkeypatch.delenv("JXLPHOTO_SETTINGS", raising=False)
        for n, m in app.modules.items():
            monkeypatch.setitem(sys.modules, n, m)

    def request(self, **change):
        d = {"schema": 1, "task": "archive_tiff", "name": "Travel", "source": str(self.src),
             "output": str(self.lib / "Travel - JXL masters"), "lists": str(self.tmp / "data" / "lists"),
             "distance": 0.1, **change}
        return {k: v for k, v in d.items() if v is not Ellipsis}

    def ask(self, line, args):
        """(exit code, stdout) of one call."""
        if self.real:
            r = subprocess.run([sys.executable, str(self.app / "jxl_photo.py"), "preset", "--json",
                                *args], input=line, capture_output=True, env=self.env, timeout=300)
            return r.returncode, r.stdout.decode("ascii")
        self.capsys.readouterr()
        with self.mp.context() as m:
            m.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(line)))
            m.setattr(self.w, "RICH_AVAILABLE", self.w.RICH_AVAILABLE)
            m.setattr(self.w, "console", self.w.console)
            code = self.w._preset_main(["--json", *args])
        return code, self.capsys.readouterr().out

    def raw(self, line, *args):
        code, out = self.ask(line, args)
        lines = out.splitlines()
        assert len(lines) == 1 and out.isascii(), out
        a = json.loads(lines[0])
        assert a["schema"] == 1 and a["done"] is (code == 0), a
        assert a["done"] or (code in (1, 2) and a["why"] and a["error"]), a
        return code, a

    def save(self, **change):
        return self.raw(json.dumps(self.request(**change)).encode() + b"\n", "--do", "save")

    def forget(self, name, was):
        return self.raw(json.dumps({"schema": 1, "name": name}).encode() + b"\n",
                        "--do", "forget", "--was", was)

    def folders(self, value):
        return self.raw(b"", "--do", "folders", "--value", str(value))

    def write(self, presets=None, **more):
        self.config.write_text(json.dumps({"default_workers": 6, "presets": presets or {}, **more},
                                          ensure_ascii=False), encoding="utf-8")

    def presets(self):
        return json.loads(self.config.read_text(encoding="utf-8"))["presets"]

    def files(self):
        """Everything of the user's folder and of the lists, by its bytes."""
        return {str(f.relative_to(self.tmp)): f.read_bytes() for d in ("home 家", "data", HOSTILE)
                for f in (self.tmp / d).rglob("*") if f.is_file()}


class App:
    """A copy of the scripts, and its modules as the wizard loads them."""

    def __init__(self, folder):
        self.folder = folder
        for n in NAMES:
            py_compile.compile(shutil.copy(SCRIPTS / f"{n}.py", folder))
        mine = {n: sys.modules.pop(n, None) for n in NAMES}
        sys.path.insert(0, str(folder))
        try:
            self.modules = {n: importlib.import_module(n) for n in NAMES}
        finally:
            sys.path.remove(str(folder))
            for n, m in mine.items():
                sys.modules.pop(n, None)
                if m is not None:
                    sys.modules[n] = m
        assert all(Path(m.__file__).parent == folder for m in self.modules.values())


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    return App(tmp_path_factory.mktemp("app"))


@pytest.fixture
def kit(tmp_path, app, monkeypatch, capsys):
    return Kit(tmp_path, app, monkeypatch, capsys)


@pytest.fixture
def real(kit):
    """Every call a run of the program."""
    kit.real = True
    return kit


def refused(kit, answer, why, code=2):
    rc, a = answer
    assert (rc, a["why"]) == (code, why), a
    return a


# ---- save -------------------------------------------------------------------

def test_the_first_preset_of_all(real):
    kit = real
    """No presets file yet: the menu's writer makes it, in its place."""
    rc, a = kit.save(workers=3, effort=8)
    assert rc == 0, a
    assert Path(a["file"]) == kit.config and Path(a["list"]).parent == kit.tmp / "data" / "lists"
    p = kit.presets()["Travel"]
    assert p["schema"] == 2 and p["job"]["task"] == "archive_tiff" and p["job"]["mode"] == 99
    assert (p["last_workers"], p["last_effort"], p["last_distance"]) == (3, 8, 0.1)
    assert p["last_manifest_path"] == a["list"]
    assert p["last_advanced_options"] == {"overwrite": False, "sync": True}
    # every master is decoded and compared as it is written
    assert p["last_expert_flags"] == "--verify-roundtrip"
    with open(a["list"], encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    assert rows == [["Source", "Destination", "Mode", "Direction", "KeepFolders"],
                    [str(kit.src), str(kit.lib / "Travel - JXL masters"), "2", "tiff2jxl", "yes"]]
    assert not (kit.lib / "Travel - JXL masters").exists()


def test_the_presets_file_beside_the_scripts_comes_first(kit, tmp_path):
    here = tmp_path / "own app"
    shutil.copytree(kit.app, here, ignore=shutil.ignore_patterns("__pycache__"))
    (here / CONFIG).write_text(json.dumps({"presets": {"M": MINE}}), encoding="utf-8")
    kit.app, kit.real = here, True
    rc, a = kit.save()
    assert rc == 0 and Path(a["file"]) == here / CONFIG and not kit.config.exists()
    assert set(json.loads((here / CONFIG).read_text(encoding="utf-8"))["presets"]) == {"M", "Travel"}


def test_the_other_presets_stay_and_a_taken_name_gets_a_number(kit):
    kit.write({"MASTERS": MINE, "travel": {**MINE, "last_workers": 9}}, last_input_dir="D:\\写真",
              task_memory={"archive_tiff": {"last_workers": 5}})
    before = json.loads(kit.config.read_text(encoding="utf-8"))
    rc, a = kit.save()
    assert rc == 0 and a["name"] == "Travel 2"
    rc, b = kit.save()
    assert rc == 0 and b["name"] == "Travel 3" and b["list"] != a["list"]
    after = json.loads(kit.config.read_text(encoding="utf-8"))
    assert {k: after["presets"][k] for k in before["presets"]} == before["presets"]
    assert all(after[k] == before[k] for k in before if k != "presets")
    assert set(after["presets"]) == {"MASTERS", "travel", "Travel 2", "Travel 3"}


def test_a_list_file_is_never_written_over(kit):
    lists = kit.tmp / "data" / "lists"
    lists.mkdir(parents=True)
    (lists / "Travel.csv").write_text("of a run cut short")
    rc, a = kit.save()
    assert rc == 0 and Path(a["list"]).name == "Travel (2).csv"
    assert (lists / "Travel.csv").read_text() == "of a run cut short"
    assert sorted(f.name for f in lists.iterdir()) == ["Travel (2).csv", "Travel.csv"]


@pytest.mark.parametrize("name,file", [("旅 100%d [x]", "旅 100%d [x].csv"), ("a/b:c*", "a_b_c_.csv"),
                                       ("nul", "_nul.csv"), ("x" * 40, "x" * 40 + ".csv")])
def test_names(kit, name, file):
    rc, a = kit.save(name=name)
    assert rc == 0 and a["name"] == name and Path(a["list"]).name == file, a
    rc, a = kit.save(name=name)
    assert rc == 0 and a["name"] == name[:38] + " 2"


BAD_PRESETS = {
    "cut short": b'{"presets": {"MASTERS": {"last_wor',
    "empty": b"",
    "not an object": b"[]",
    "no text": b"\xff\xfe\x00\x01",
    "presets a list": b'{"presets": []}',
    "a preset that is none": b'{"presets": {"A": 1}}',
    "a word twice": b'{"presets": {}, "presets": {}}',
}
NEWER = {
    "an unknown field": b'{"presets": {}, "pages": 2}',
    "a preset of another form": b'{"presets": {"A": {"schema": 3, "job": {}}}}',
}


@pytest.mark.parametrize("do", ["save", "forget", "folders"])
@pytest.mark.parametrize("case", [*BAD_PRESETS, *NEWER])
def test_a_presets_file_that_cannot_be_read_or_is_newer_is_never_touched(kit, do, case):
    """The menu sets such a file aside and starts a new one; from here never."""
    kit.config.write_bytes({**BAD_PRESETS, **NEWER}[case])
    before = kit.files()
    work = kit.tmp / "work"
    work.mkdir()
    a = refused(kit, {"save": kit.save, "forget": lambda: kit.forget("A", "x"),
                      "folders": lambda: kit.folders(work)}[do](),
                "newer" if case in NEWER else "unreadable")
    assert a["file"] == str(kit.config) and str(kit.config) in a["error"]
    assert kit.files() == before and not list(work.iterdir())


def test_a_presets_file_nobody_may_read(kit):
    kit.config.mkdir()                  # opening it fails, whoever asks
    refused(kit, kit.save(), "unreadable")
    assert kit.config.is_dir() and not (kit.tmp / "data").exists()


# every word that would delete, move, overwrite, pass an option or relax a check
WORDS = ["delete", "delete_source", "delete_skipped", "move", "move_originals", "overwrite",
         "expert_flags", "options", "flags", "advanced_options", "extra_options", "guard",
         "overwrite_guard", "no_verify", "verify", "strip", "mode", "staging", "Check", "size ",
         "on_imperfect", "provenance", "exclude_folders", "keep_folders", "last_workers"]


@pytest.mark.parametrize("word", WORDS)
def test_an_unknown_word_is_refused(kit, word):
    for value in (True, False, None, ""):
        a = refused(kit, kit.save(**{word: value}), "word")
        assert a["word"] == word
    assert kit.files() == {}


@pytest.mark.parametrize("task,word,value", [
    ("archive_jpeg", "distance", 0), ("archive_jpeg", "check", True), ("archive_jpeg", "size", 100),
    ("derive_jxl", "check", True), ("archive_tiff", "size", 3072), ("archive_tiff", "sharpen", "none")])
def test_a_word_of_another_task_is_refused(kit, task, word, value):
    a = refused(kit, kit.save(**{"distance": ..., "task": task, word: value}), "word")
    assert a["word"] == word and kit.files() == {}


@pytest.mark.parametrize("change", [
    {"schema": 2}, {"schema": True}, {"schema": 1.0}, {"task": "restore_tiff"}, {"task": "export_jpeg"},
    {"task": None}, {"name": ""}, {"name": "-x"}, {"name": " x"}, {"name": "x" * 41}, {"name": "a\nb"},
    {"name": 1}, {"source": "Travel"}, {"source": ""}, {"source": "C:Travel"}, {"output": "\\x\ty"},
    {"output": None}, {"lists": "lists"}, {"workers": 0}, {"workers": 33}, {"workers": True},
    {"workers": "4"}, {"effort": 0}, {"effort": 11}, {"distance": -0.1}, {"distance": 26},
    {"distance": "0.1"}, {"distance": True}, {"check": False}, {"check": 1}, {"filled": 1},
    {"name": "\ud800"}, {"output": "D:\\\ud800"},      # half a character: no file can hold it
    pytest.param({"source": "\\Photos"}, marks=pytest.mark.skipif(os.name != "nt", reason="drives")),
    {"task": "derive_jxl", "size": 0}, {"task": "derive_jxl", "size": 10.5},
    {"task": "derive_jxl", "sharpen": "much"}, {"task": "derive_jxl", "sharpen": ["screen"]}],
    ids=lambda c: ascii(c)[:40])
def test_a_wrong_value_is_refused(kit, change):
    a = refused(kit, kit.save(**change), "value")
    assert a["word"] == list(change)[-1] and kit.files() == {}


def test_a_folder_that_climbs_is_refused(kit):
    refused(kit, kit.save(output=str(kit.lib / "a" / ".." / ".." / "x")), "value")


@pytest.mark.parametrize("word", ["schema", "task", "name", "source", "output", "lists"])
def test_a_missing_word(kit, word):
    assert refused(kit, kit.save(**{word: ...}), "missing")["word"] == word
    assert kit.files() == {}


@pytest.mark.parametrize("line", [b"", b"\n", b"{", b"[]\n", b"null\n", b"\xff\n", b'{"a": NaN}\n',
                                  b'{"schema": 1, "schema": 1}\n', b"[" * 100000 + b"\n"])
def test_a_request_that_is_none(kit, line):
    refused(kit, kit.raw(line, "--do", "save"), "request")
    refused(kit, kit.raw(line, "--do", "forget", "--was", "x"), "request")
    assert kit.files() == {}


@pytest.mark.parametrize("args", [
    ["--was", "x"], ["--value", "x"], ["--do"], ["--do", "delete"], ["--do", "save", "--was", "x"], ["--do", "save", "--force"],
    ["--do", "forget"], ["--do", "forget", "--value", "x"], ["--do", "folders"],
    ["--do", "folders", "--value", "x", "--was", "y"], ["--do", "save", "x"], ["--d", "save"]],
    ids=lambda a: " ".join(a) or "nothing")
def test_a_wrong_command_line(kit, args):
    refused(kit, kit.raw(json.dumps(kit.request()).encode() + b"\n", *args), "command")
    assert kit.files() == {}


def test_what_it_can_do(real):
    """Asked without --do: the window shows its button by this, and the last line
    of every other answer reads as one of `setup --json`."""
    code, out = real.ask(b"", [])
    assert code == 0 and json.loads(out.splitlines()[-1])["do"] == ["save", "forget", "folders"]
    assert real.files() == {}
    assert real.save()[1]["changed"] is True


def test_the_help_names_nothing_of_it(real):
    kit = real
    r = subprocess.run([sys.executable, str(kit.app / "jxl_photo.py"), "--help"],
                       capture_output=True, text=True, encoding="utf-8", env=kit.env)
    assert r.returncode == 0 and "preset --json" not in r.stdout and "--was" not in r.stdout
    refused(kit, kit.raw(b"", "--help"), "command")


# -- the folders of a routine

def test_a_result_folder_with_files_needs_the_callers_word(kit):
    out = kit.lib / "Travel - JXL masters"
    (out / "deep" / "er").mkdir(parents=True)
    assert kit.save()[0] == 0                       # only empty folders in it
    (out / "deep" / "er" / "note.txt").write_text("x")
    refused(kit, kit.save(name="B"), "not_empty")
    assert "B" not in kit.presets()
    rc, a = kit.save(name="B", filled=True)
    assert rc == 0, a


@pytest.mark.parametrize("source,output,why", [
    ("{lib}/Travel", "{lib}/Travel/JXL", "inside"), ("{lib}/Travel", "{lib}/Travel", "inside"),
    ("{lib}/Travel", "{lib}", "inside"), ("{lib}/Travel", "{lib}/TRAVEL/x", "inside"),
    ("{lib}/gone", "{lib}/out", "missing"), ("{lib}/a.txt", "{lib}/out", "not_a_folder"),
    ("{lib}/Travel", "{lib}/a.txt", "not_a_folder"), ("{lib}/Travel", "{lib}/a.txt/x", "not_a_folder"),
    ("{root}", "{lib}/out", "drive_root"), ("{lib}/Travel", "{away}/out", "missing"),
    ("{away}/in", "{lib}/out", "missing")])
def test_folders_that_cannot_be(kit, source, output, why):
    (kit.lib / "a.txt").write_text("x")
    away = next(f"{c}:\\" for c in "QXYZWVUTSRPONMLKJ" if not os.path.exists(f"{c}:\\"))
    names = {"lib": kit.lib, "root": kit.lib.anchor, "away": away.rstrip("\\")}
    before = kit.files()
    a = refused(kit, kit.save(source=os.path.normpath(source.format(**names)),
                              output=os.path.normpath(output.format(**names)), filled=True), why)
    assert a["error"] and kit.files() == before and not (kit.lib / "out").exists()


def test_a_junction_is_the_folder_it_leads_to(kit):
    if os.name != "nt":
        pytest.skip("junctions are Windows'")
    subprocess.run(["cmd", "/c", "mklink", "/J", str(kit.lib / "link"), str(kit.src)],
                   check=True, capture_output=True)
    refused(kit, kit.save(output=str(kit.lib / "link" / "JXL")), "inside")
    os.rmdir(kit.lib / "link")
    # and one in the source that leads to where the result would lie
    (kit.lib / "x").mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(kit.src / "link"), str(kit.lib / "x")],
                   check=True, capture_output=True)
    refused(kit, kit.save(output=str(kit.lib / "x" / "JXL")), "inside")
    os.rmdir(kit.src / "link")


@pytest.mark.skipif(os.name != "nt", reason="Windows' access rules")
@pytest.mark.parametrize("word", ["output", "lists"])
def test_a_folder_that_refuses_writes(real, word):
    """A real one: tempfile's own functions try again without end there, before
    Python 3.13 (#1143). Refused at once, and nothing written anywhere."""
    d = real.tmp / "locked"
    d.mkdir()
    before = real.files()
    with _refuses_writes(d):
        began = time.monotonic()
        a = refused(real, real.save(**{word: str(d / "new")}), "read_only")
        assert time.monotonic() - began < 25 and a["word"] == word
        refused(real, real.folders(d), "read_only")
    assert real.files() == before and not list(d.iterdir())


@pytest.mark.skipif(os.name != "nt", reason="Windows' access rules")
def test_a_presets_folder_that_refuses_writes(real):
    """Said, nothing changed, and no list is left."""
    real.write({"MASTERS": MINE})
    before = real.files()
    with _refuses_writes(real.home):
        for answer in (real.save(), real.forget("MASTERS", real.w._preset_sum("MASTERS", MINE))):
            assert refused(real, answer, "read_only")["file"] == str(real.config)
    assert real.files() == before


def test_a_share_that_does_not_answer(kit, monkeypatch):
    w = kit.w
    assert w._look_at_folder(str(kit.src), True, True) == ""
    assert not list(kit.src.iterdir())
    with monkeypatch.context() as m:
        go = threading.Event()
        m.setattr(w, "_FOLDER_ANSWER_S", 0.1)
        m.setattr(w.os, "listdir", lambda p: go.wait(20))
        assert w._look_at_folder(str(kit.src), False, False) == "no_answer"
        go.set()

    def denied(path, onerror=None, **k):
        onerror(PermissionError(13, "denied", str(path)))
        yield str(path), [], []
    with monkeypatch.context() as m:        # "could not read" is not "nothing there"
        m.setattr(w.os, "walk", denied)
        assert w._look_at_folder(str(kit.src), True, True) == "not_readable"


@pytest.mark.parametrize("text,why", [
    ('{"jxl_tiff_encoder": {"DELETE_SOURCE": true}}', "settings_delete"),
    ('{"jxl_recompressor": {"DELETE_SKIPPED": true}}', "settings_delete"),
    ('{"jxl_tiff_encoder": ', "settings"), ("[]", "settings")])
def test_a_settings_file_that_deletes_or_cannot_be_read(kit, text, why):
    kit.settings.write_text(text)
    before = kit.files()
    a = refused(kit, kit.save(), why)
    assert a["file"] == str(kit.settings) and kit.files() == before


def test_a_script_set_to_delete_is_refused_by_the_wizards_own_rule(kit, tmp_path):
    here = tmp_path / "own app"
    shutil.copytree(kit.app, here, ignore=shutil.ignore_patterns("__pycache__"))
    f = here / "jxl_tiff_encoder.py"
    text = f.read_text(encoding="utf-8")
    f.write_text(text.replace("\nDELETE_SOURCE = False", "\nDELETE_SOURCE = True"), encoding="utf-8")
    kit.app, kit.real = here, True
    a = refused(kit, kit.save(), "wizard")
    assert "DELETE_SOURCE = True" in a["error"] and kit.files() == {}
    assert kit.save(task="archive_jpeg", distance=...)[0] == 0          # another script


def test_two_photos_of_one_name_are_refused_as_a_run_would(kit):
    (kit.src / "a").mkdir()
    for n in ("a/DSC_1.tif", "a/DSC_1.tiff"):
        (kit.src / n).write_bytes(b"x")
    a = refused(kit, kit.save(), "wizard")
    assert "different files to the same output" in a["error"] and not kit.config.exists()


def test_what_the_wizard_refuses_reaches_the_program(kit, monkeypatch):
    w = kit.w
    monkeypatch.setattr(w, "_gate_registry_rules",
                        lambda menu, wf, ctx: menu._print_error("no such pair") or True)
    monkeypatch.setattr(w, "_GATE_RULES", (("x", frozenset({"common"}), w._gate_registry_rules),))
    with pytest.raises(w._PresetRefused, match="no such pair") as e:
        w._preset_save(json.dumps(kit.request()).encode())
    assert e.value.key == "wizard" and kit.files() == {}


def test_more_than_20000_photos_are_no_reason(kit):
    for i in range(210):
        d = kit.src / f"{i:03d}"
        d.mkdir()
        for j in range(100):
            (d / f"{j}.tif").touch()
    rc, a = kit.save()
    assert rc == 0, a


# -- two programs at the same moment

def test_two_windows_at_the_same_moment(kit):
    """All of them land, or say that they did not."""
    kit.write({"MASTERS": MINE})
    procs = [subprocess.Popen([sys.executable, str(kit.app / "jxl_photo.py"), "preset", "--json",
                               "--do", "save"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              env=kit.env) for _ in range(6)]
    for i, p in enumerate(procs):
        p.stdin.write(json.dumps(kit.request(name=f"T{i}")).encode() + b"\n")
        p.stdin.close()
    said = [json.loads(p.stdout.read()) for p in procs]
    assert [p.wait() for p in procs] and any(a["done"] for a in said)
    assert all(a["done"] or a["why"] in ("busy", "again") for a in said), said
    assert set(kit.presets()) == {"MASTERS"} | {a["name"] for a in said if a["done"]}


def test_a_preset_that_is_not_there_afterwards(kit, monkeypatch):
    """A menu that saved in between with what it knew: "again", no list left."""
    kit.write({"MASTERS": MINE})
    before = kit.files()
    w = kit.w
    write = w.ConfigManager._write_config

    def overwritten(self, data):
        old = self.config_path.read_bytes()
        write(self, data)
        self.config_path.write_bytes(old)
    monkeypatch.setattr(w.ConfigManager, "_write_config", overwritten)
    for do in (lambda: w._preset_save(json.dumps(kit.request()).encode()),
               lambda: w._preset_forget(b'{"schema": 1, "name": "MASTERS"}',
                                        w._preset_sum("MASTERS", MINE))):
        with pytest.raises(w._PresetRefused) as e:
            do()
        assert e.value.key == "again"
    assert kit.files() == before


@pytest.mark.parametrize("before", ["_load_config", "save_config"])
@pytest.mark.parametrize("do", ["save", "forget", "folders"])
def test_a_presets_file_that_breaks_a_moment_later(owner, monkeypatch, do, before):
    """Whole when it was looked at, unreadable when the menu's reader or writer
    opens it (another program writes it): still never set aside nor replaced."""
    w, bad = owner.w, owner.config.read_bytes()[:200]
    was = owner.config.read_bytes()
    step = getattr(w.ConfigManager, before)

    def on_a_broken_file(self):
        if self.config_path == owner.config:
            owner.config.write_bytes(bad)
        return step(self)
    monkeypatch.setattr(w.ConfigManager, before, on_a_broken_file)
    with pytest.raises(w._PresetRefused) as e:
        {"save": lambda: w._preset_save(json.dumps(owner.request()).encode()),
         "forget": lambda: w._preset_forget(b'{"schema": 1, "name": "V1"}',
                                            w._preset_sum("V1", MINE)),
         "folders": lambda: w._preset_work_folder(str(owner.work))}[do]()
    assert owner.config.read_bytes() == bad         # another program's: left as it is
    if do == "folders":
        assert e.value.key == "again" and json.loads(owner.settings.read_bytes()) == OTHER
        assert any((owner.home / n).read_bytes() == was for n in copies(owner))
    else:
        assert e.value.key == "unreadable"
    assert not [f for f in owner.home.iterdir() if ".corrupt-" in f.name]


def test_an_open_menu_keeps_what_was_made(kit, monkeypatch):
    kit.write({"MASTERS": MINE})
    w = kit.w
    menu = w.ConfigManager()                # opened before
    rc, a = kit.save()
    menu.save_last_session(input_dir="D:\\x")
    assert rc == 0 and set(kit.presets()) == {"MASTERS", "Travel"}
    assert kit.forget("Travel", a["sum"])[0] == 0
    menu.save_last_session(input_dir="D:\\y")
    assert set(kit.presets()) == {"MASTERS"}


# ---- forget -----------------------------------------------------------------

def test_forget_takes_only_what_is_still_as_it_was_made(kit):
    kit.write({"MASTERS": MINE})
    a, b = kit.save()[1], kit.save()[1]
    presets = kit.presets()
    before = kit.files()
    refused(kit, kit.forget("Travel", "0" * 64), "changed")
    refused(kit, kit.forget("Travel", b["sum"]), "changed")         # another preset's sum
    refused(kit, kit.forget("Trave", a["sum"]), "gone")
    refused(kit, kit.forget("travel", a["sum"]), "gone")
    assert kit.files() == before
    rc, said = kit.forget("Travel", a["sum"])
    assert rc == 0 and said["list"] == a["list"]
    del presets["Travel"]
    assert kit.presets() == presets
    assert Path(a["list"]).is_file()                                # its caller's
    refused(kit, kit.forget("Travel", a["sum"]), "gone")


@pytest.mark.parametrize("key,value", [("last_workers", 9), ("last_distance", 1.0),
                                       ("saved_at", "2027-01-01 00:00"), ("note", "mine")])
def test_a_preset_somebody_changed_is_not_forgotten(kit, key, value):
    a = kit.save()[1]
    data = json.loads(kit.config.read_text(encoding="utf-8"))
    data["presets"]["Travel"][key] = value
    kit.config.write_text(json.dumps(data), encoding="utf-8")
    before = kit.files()
    refused(kit, kit.forget("Travel", a["sum"]), "changed")
    assert kit.files() == before


def test_a_preset_the_menu_saved_again_is_not_forgotten(kit, monkeypatch):
    a = kit.save(workers=2)[1]
    w = kit.w
    cm = w.ConfigManager()
    s = w._preset_session(cm.config.presets["Travel"])
    cm.save_preset("Travel", {**s, "last_workers": 3})
    refused(kit, kit.forget("Travel", a["sum"]), "changed")


@pytest.mark.parametrize("request_", [{"schema": 1, "name": "Travel", "force": True},
                                      {"schema": 1, "name": "Travel", "list": True}])
def test_forget_has_no_other_word(kit, request_):
    a = kit.save()[1]
    refused(kit, kit.raw(json.dumps(request_).encode() + b"\n", "--do", "forget", "--was", a["sum"]),
            "word")
    assert "Travel" in kit.presets()


# ---- folders ----------------------------------------------------------------

OTHER = {"jxl_tiff_encoder": {"CJXL_EFFORT": 9, "TEMP_DIR": "E:\\old"}, "note": "写真"}


def job(preset, w=None):
    """The menu's own form of a preset (its staging folder stands in it twice)."""
    options = {k[5:]: v for k, v in preset.items() if k.startswith("last_")}
    return {"schema": 2, "job": {"task": "archive_tiff", "source": None, "dest": None, "mode": 7,
                                 "options": options, "expert_flags": None, "manifest_path": None},
            **preset}


@pytest.fixture
def owner(kit):
    """Both files as an owner has them, and an empty folder on another place."""
    kit.write({"V1": MINE, "V2": job(MINE), "NONE": {**MINE, "last_staging": ""},
               "ABSENT": {k: v for k, v in MINE.items() if k != "last_staging"}},
              last_staging="E:\\old staging", default_effort=7)
    kit.settings.write_text(json.dumps(OTHER, ensure_ascii=False), encoding="utf-8")
    kit.work = kit.tmp / "work 作業 [x]"
    kit.work.mkdir()
    return kit


def copies(kit):
    return sorted(f.name for f in kit.home.iterdir() if ".before-" in f.name)


def test_the_work_folder_in_both_files_and_nothing_else(owner):
    owner.real = True
    was = {f: f.read_bytes() for f in (owner.config, owner.settings)}
    presets = owner.presets()
    rc, a = owner.folders(owner.work)
    assert rc == 0, a
    staging, temp = str(owner.work / "staging"), str(owner.work / "temp")
    assert (a["staging"], a["temp"], a["presets"]) == (staging, temp, ["V1", "V2"])
    assert sorted(f.name for f in owner.work.iterdir()) == ["staging", "temp"]
    now = json.loads(owner.settings.read_text(encoding="utf-8"))
    for m in NAMES[2:]:
        assert (now[m].pop("TEMP_DIR"), now[m].pop("TEMP2_DIR")) == (temp, staging)
    assert now == {**{m: {} for m in NAMES[2:]}, "jxl_tiff_encoder": {"CJXL_EFFORT": 9},
                   "note": "写真"}
    for n in ("V1", "V2"):
        presets[n]["last_staging"] = staging
    presets["V2"]["job"]["options"]["staging"] = staging
    assert owner.presets() == presets
    after = json.loads(owner.config.read_text(encoding="utf-8"))
    assert after["last_staging"] == "E:\\old staging" and after["default_workers"] == 6
    # both dated copies are the files as they were
    assert {Path(c).read_bytes() for c in a["copies"]} == set(was.values())
    assert copies(owner) == sorted(Path(c).name for c in a["copies"]) and len(a["copies"]) == 2


def test_the_scripts_use_the_folder(owner):
    assert owner.folders(owner.work)[0] == 0
    for m in NAMES[2:]:
        r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, sys.argv[1]); "
                            f"import {m} as m; print(ascii([m.TEMP_DIR, m.TEMP2_DIR]))",
                            str(owner.app)], capture_output=True, text=True, env=owner.env)
        assert r.stdout.strip() == ascii([str(owner.work / "temp"), str(owner.work / "staging")])


def test_no_settings_file_and_no_presets_yet(kit):
    work = kit.tmp / "work"
    work.mkdir()
    rc, a = kit.folders(work)
    assert rc == 0 and a["presets"] == a["copies"] == []
    assert kit.settings.is_file() and not kit.config.exists()


def test_twice_and_to_another_folder(owner):
    assert owner.folders(owner.work)[0] == 0
    before = owner.files()
    rc, a = owner.folders(owner.work)
    assert rc == 0 and a["changed"] is False and a["presets"] == a["copies"] == []
    assert owner.files() == before              # no copies of what does not change
    (owner.tmp / "w2").mkdir()
    rc, a = owner.folders(owner.tmp / "w2")
    assert rc == 0 and a["presets"] == ["V1", "V2"]


@pytest.mark.parametrize("value,why", [("relative", "missing"), ("{work}/gone", "missing"),
                                       ("{work}/..", "missing"), ("{work}/100%", "percent"),
                                       ("{work}/file", "missing"), ("{root}", "drive_root")])
def test_a_folder_that_cannot_be(owner, value, why):
    (owner.work / "100%").mkdir()
    (owner.work / "file").write_text("x")
    before = owner.files()
    refused(owner, owner.folders(value.format(work=owner.work, root=owner.work.anchor)), why)
    assert owner.files() == before and not (owner.work / "100%" / "temp").exists()
    assert not Path(owner.work.anchor, "staging", "x").exists()


@pytest.mark.parametrize("value", ["", "E:\\elsewhere.json"])
def test_settings_given_by_the_environment(owner, value):
    owner.mp.setenv("JXLPHOTO_SETTINGS", value)
    before = owner.files()
    refused(owner, owner.folders(owner.work), "settings_env")
    assert owner.files() == before and not list(owner.work.iterdir())


@pytest.mark.parametrize("text", ["{", "[]", '{"jxl_recompressor": 1}', '{"a": 1, "a": 2}'])
def test_a_settings_file_that_cannot_be_read_changes_nothing(owner, text):
    owner.settings.write_text(text)
    before = owner.files()
    a = refused(owner, owner.folders(owner.work), "settings")
    assert a["file"] == str(owner.settings)
    assert owner.files() == before and not list(owner.work.iterdir())


@pytest.mark.parametrize("which", ["it was not written", "the write fails", "the settings"])
def test_if_a_folder_is_not_there_afterwards_nothing_is(owner, monkeypatch, which):
    w = owner.w
    before = owner.files()
    write, overlay = w.ConfigManager._write_config, w._write_overlay_file

    def config(self, data):
        if which == "the write fails":
            raise PermissionError(13, "held")
        if which != "it was not written":
            write(self, data)

    def settings(path, data):
        overlay(path, data)
        if which == "the settings":     # another program, with what it knew
            path.write_text(json.dumps(OTHER, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(w.ConfigManager, "_write_config", config)
    monkeypatch.setattr(w, "_write_overlay_file", settings)
    with pytest.raises(w._PresetRefused) as e:
        w._preset_work_folder(str(owner.work))
    assert e.value.key == "again" and "This command changed nothing" in str(e.value)
    after = owner.files()
    assert {k: v for k, v in after.items() if ".before-" not in k} == before
    assert len(copies(owner)) == 2


@pytest.mark.parametrize("fails", [False, True])
@pytest.mark.parametrize("when", ["_write_overlay_file", "_can_be_replaced", "_dated_copy"])
def test_what_the_menu_saves_in_between_stays(owner, monkeypatch, when, fails):
    """The checker's case: "Novo", saved between the two writes, was taken back with
    the rest, and the answer said "both files are as they were"."""
    w = owner.w
    step, once = getattr(w, when), []

    def saves(*a):
        if not once:
            once.append(1)
            menu = w.ConfigManager()
            menu.save_preset("Novo", {**MINE, "last_input_dir": "X:/n"})
        return step(*a)
    monkeypatch.setattr(w, when, saves)
    if fails:
        load = w._presets_file

        def not_moved(path):            # the last look sees another staging folder
            d = load(path)
            if d and len(copies(owner)) == 2 and all(
                    p.get("last_staging") != "E:\\old staging" for p in d["presets"].values()):
                d["presets"]["V1"]["last_staging"] = "?"
            return d
        monkeypatch.setattr(w, "_presets_file", not_moved)
        with pytest.raises(w._PresetRefused) as e:
            w._preset_work_folder(str(owner.work))
        assert e.value.key == "again" and json.loads(owner.settings.read_bytes()) == OTHER
        staging = "E:\\old staging"
    else:
        w._preset_work_folder(str(owner.work))
        staging = str(owner.work / "staging")
    now = owner.presets()
    assert set(now) == {"V1", "V2", "NONE", "ABSENT", "Novo"}
    assert {now[n]["last_staging"] for n in ("V1", "V2", "Novo")} == {staging}


def test_a_file_changed_by_another_program_is_not_put_back(owner, monkeypatch):
    """Not what this command wrote any more: it stays, and the answer says so."""
    w = owner.w
    overlay = w._write_overlay_file
    theirs = {"jxl_tiff_encoder": {"CJXL_EFFORT": 3}}

    def settings(path, data):
        overlay(path, data)
        path.write_text(json.dumps(theirs), encoding="utf-8")
    monkeypatch.setattr(w, "_write_overlay_file", settings)
    with pytest.raises(w._PresetRefused) as e:
        w._preset_work_folder(str(owner.work))
    assert "change was left in" in str(e.value) and str(owner.settings) in str(e.value)
    assert json.loads(owner.settings.read_bytes()) == theirs


@pytest.mark.skipif(os.name != "nt", reason="Windows holds an open file")
@pytest.mark.parametrize("which", ["config", "settings"])
@pytest.mark.parametrize("how", ["read-only", "open elsewhere"])
def test_a_file_nobody_may_replace(owner, how, which):
    path = getattr(owner, which)
    before = owner.files()
    held = open(path, "rb")             # Python shares reading and writing, not a new name
    if how == "read-only":
        held.close()
        path.chmod(0o444)
    try:
        said = [owner.folders(owner.work)]
        if which == "config":
            said += [owner.save(), owner.forget("V1", owner.w._preset_sum("V1", MINE))]
        for answer in said:
            assert refused(owner, answer, "read_only")["file"] == str(path)
    finally:
        held.close()
        path.chmod(0o644)
    assert owner.files() == before and not list(owner.work.iterdir())
    assert owner.folders(owner.work)[0] == 0


@pytest.mark.skipif(os.name != "nt", reason="Windows' device names")
def test_a_name_windows_cannot_follow_is_missing(owner):
    device = "\\\\?\\GLOBALROOT\\Device"
    before = owner.files()
    refused(owner, owner.save(source=device), "missing")
    refused(owner, owner.save(output=device), "missing")
    refused(owner, owner.folders(device), "missing")
    assert owner.files() == before


def test_every_folder_has_the_time_limit(owner, monkeypatch):
    """Any look at a share that says nothing, not only the last one's."""
    w, go = owner.w, threading.Event()
    real_key = w._common._real_key
    monkeypatch.setattr(w, "_FOLDER_ANSWER_S", 0.3)
    before = owner.files()
    for word in ("source", "output", "value"):
        dead = str(owner.work / word)
        (owner.work / word).mkdir()
        monkeypatch.setattr(w._common, "_real_key",
                            lambda p, dead=dead: go.wait(20) if p == dead else real_key(p))
        with pytest.raises(w._PresetRefused) as e:
            if word == "value":
                w._preset_work_folder(dead)
            else:
                w._preset_save(json.dumps(owner.request(**{word: dead})).encode())
        assert (e.value.key, e.value.more) == ("no_answer", {"word": word})
    go.set()
    assert owner.files() == before


def test_a_menu_open_meanwhile_keeps_the_new_folder(owner, monkeypatch):
    w = owner.w
    menu = w.ConfigManager()
    assert owner.folders(owner.work)[0] == 0
    menu.save_last_session(input_dir="D:\\x")
    assert owner.presets()["V2"]["job"]["options"]["staging"] == str(owner.work / "staging")


# ---- killed at every step ----------------------------------------------------

# Ends its own process, as a kill does, right before the n-th thing it does to a
# file or folder of the test's.
KILLER = RUN + r'''
import os, sys
n, root, script = int(sys.argv[1]), sys.argv[2].lower(), sys.argv[3]
sys.argv = sys.argv[3:]
seen = 0
def hook(event, args):
    global seen
    if event == "open":
        if not (isinstance(args[1], str) and set(args[1]) & set("wax+")) and not args[2] & 3:
            return
    elif event not in ("os.rename", "os.remove", "os.mkdir", "os.rmdir", "os.link"):
        return
    if root in str(args[0]).lower():
        seen += 1
        if seen == n:
            os.kill(os.getpid(), 9)
sys.addaudithook(hook)
sys.path.insert(0, os.path.dirname(script))
run_script(script)
'''


def every_kill(kit, tmp_path, line, args, reset, check):
    """`check(done)` after a kill before each step in turn; the last run ends by
    itself. The number of kills."""
    f = tmp_path / "killer.py"
    f.write_text(KILLER)
    for n in range(1, 200):
        reset()
        r = subprocess.run([sys.executable, str(f), str(n), str(kit.tmp), str(kit.app / "jxl_photo.py"),
                            "preset", "--json", *args], input=line, capture_output=True, env=kit.env)
        check(bool(r.stdout))
        if r.returncode == 0:
            assert json.loads(r.stdout)["done"]
            return n - 1
        assert r.returncode == 9 or r.returncode < 0, (r.returncode, r.stdout, r.stderr[-1500:])
    raise AssertionError("it never ended")


def wipe(kit):
    """What a killed run left goes, the lists too: each one would cost the next
    run a step more."""
    for f in kit.home.iterdir():
        f.unlink()
    shutil.rmtree(kit.tmp / "data", ignore_errors=True)


@pytest.mark.own_process
def test_save_killed_at_every_step(kit, tmp_path):
    kit.write({"MASTERS": MINE})
    old = kit.config.read_bytes()
    states = set()

    def reset():
        wipe(kit)
        kit.config.write_bytes(old)

    def check(done):
        presets = kit.presets()                 # whole, whatever happened
        assert presets.pop("MASTERS") == MINE
        if presets:
            assert Path(presets["Travel"]["last_manifest_path"]).is_file()
        assert not done or presets
        states.add(bool(presets))
    kills = every_kill(kit, tmp_path, json.dumps(kit.request()).encode() + b"\n", ["--do", "save"],
                       reset, check)
    assert kills >= 6 and states == {True, False}, (kills, states)


@pytest.mark.own_process
def test_forget_killed_at_every_step(kit, tmp_path):
    kit.write({"MASTERS": MINE})
    a = kit.save()[1]
    old = kit.config.read_bytes()
    made = kit.presets()["Travel"]

    def reset():
        wipe(kit)
        kit.config.write_bytes(old)

    def check(done):
        presets = kit.presets()
        assert presets in ({"MASTERS": MINE}, {"MASTERS": MINE, "Travel": made})
    kills = every_kill(kit, tmp_path, b'{"schema": 1, "name": "Travel"}\n',
                       ["--do", "forget", "--was", a["sum"]], reset, check)
    assert kills >= 3, kills


@pytest.mark.own_process
def test_folders_killed_at_every_step(owner, tmp_path):
    old = {f: f.read_bytes() for f in (owner.config, owner.settings)}
    presets = owner.presets()
    new = str(owner.work / "staging")

    def reset():
        wipe(owner)
        shutil.rmtree(owner.work)
        owner.work.mkdir()
        for f, data in old.items():
            f.write_bytes(data)

    def check(done):
        now, settings = owner.presets(), json.loads(owner.settings.read_text(encoding="utf-8"))
        assert settings == OTHER or settings["jxl_recompressor"]["TEMP2_DIR"] == new
        if now != presets:
            assert now["V1"]["last_staging"] == now["V2"]["job"]["options"]["staging"] == new
        # whichever folder a file names is there
        assert (now == presets and settings == OTHER) or (owner.work / "staging").is_dir()
        assert (settings == OTHER) or (owner.work / "temp").is_dir()
    kills = every_kill(owner, tmp_path, b"", ["--do", "folders", "--value", str(owner.work)],
                       reset, check)
    assert kills >= 10, kills


# ---- with real photos --------------------------------------------------------

@needs_tools
def test_three_presets_in_a_chain_run_as_they_were_made(kit):
    """Masters, packed JPEGs, and smaller copies of each; run, run again, then a
    photo exported again. The originals and the archives stay as they are."""
    write_tiff(kit.src / "a [1]" / "DSC_1.tif", 1)
    write_tiff(kit.src / "b" / "DSC_1.tif", 2)
    write_jpeg(kit.src / "b" / "phone 写.jpg", 3)
    masters, packed = kit.lib / "Travel - JXL masters", kit.lib / "Travel - JPEGs as JXL"
    small, small2 = kit.lib / "Travel - Smaller", kit.lib / "Travel - Smaller 2"
    for d in (masters, packed):
        d.mkdir()                               # the window makes them, empty
    size = {"task": "derive_jxl", "distance": 1, "size": 100, "sharpen": "screen", "effort": 3}
    for change in ({"name": "M", "effort": 3}, {"name": "J", "task": "archive_jpeg", "distance": ...,
                                                "output": str(packed), "effort": 3},
                   {"name": "S", "source": str(masters), "output": str(small), **size},
                   {"name": "S2", "source": str(packed), "output": str(small2), **size}):
        rc, a = kit.save(**change)
        assert rc == 0, a

    def go(name):
        r = subprocess.run([sys.executable, str(kit.app / "jxl_photo.py"), "--run-preset", name],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=kit.env, stdin=subprocess.DEVNULL)
        assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-1000:]
        t = next(ln for ln in r.stdout.splitlines() if "TOTAL files" in ln).split()
        return [int(x) for x in t[2:7]], r.stdout       # ok, overwritten, skipped, errors, ...

    originals = {f: f.read_bytes() for f in kit.src.rglob("*") if f.is_file()}
    first = {n: go(n) for n in ("M", "J", "S", "S2")}
    assert [first[n][0][0] for n in first] == [2, 1, 2, 1], first
    assert first["M"][1].count("Round-trip verified page") == 2 or \
        "Round-trip verification of every page written" in first["M"][1]
    assert {f.relative_to(masters).as_posix(): holds(f) for f in masters.rglob("*.jxl")} == \
        {"a [1]/DSC_1.jxl": 1, "b/DSC_1.jxl": 2}
    assert [f.relative_to(small).as_posix() for f in sorted(small.rglob("*.jxl"))] == \
        ["a [1]/DSC_1.jxl", "b/DSC_1.jxl"]
    assert [f.name for f in small2.rglob("*.jxl")] == ["phone 写.jxl"]
    made = {f: f.read_bytes() for f in kit.lib.rglob("*.jxl")}
    again = {n: go(n)[0] for n in ("M", "J", "S", "S2")}
    assert all(x[0] == 0 and x[2] == first[n][0][0] for n, x in again.items()), again
    assert {f: f.read_bytes() for f in made} == made
    write_tiff(kit.src / "b" / "DSC_1.tif", 1, date=time.time() + 60)
    assert go("M")[0][0] == 1 and holds(masters / "b" / "DSC_1.jxl") == 1
    assert {f: f.read_bytes() for f in originals if f.name != "DSC_1.tif"} == \
        {f: d for f, d in originals.items() if f.name != "DSC_1.tif"}
