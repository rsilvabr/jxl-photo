#!/usr/bin/env python3
"""Round 131: `jxl_photo.py setup` keeps which programs jxl-photo runs.

One test per row of the plan's section 5 (261223_round131_plan.md). The fake
tools, the JSON copy of the PATH and the hostile folder are test_setup_tools';
the programs file is a file of the test (JXLPHOTO_PROGRAMS)."""

import json
import os
import shutil
import sys
import tempfile
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_setup_tools import (  # noqa: E402,F401
    TESTED, WINDOWS, RecordingUI, _fake_tools_are_startable, all_tools, env, fake_probe,
    libjxl, py_ok, tool, wp)

pytestmark = pytest.mark.skipif(not WINDOWS, reason="the setup's PATH model is Windows'")
c = wp._common


@pytest.fixture
def pf(env, monkeypatch):  # noqa: F811
    """The programs file of the test, empty at its start (it does not exist),
    in the user folder: the place the setup writes when there is none."""
    home = env.root / "home [1]"
    home.mkdir()
    monkeypatch.delenv("JXLPHOTO_PROGRAMS")
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setattr(wp, "SCRIPT_DIR", env.root / "scripts")
    monkeypatch.setattr(wp, "_tiny_picture_problem", lambda folder: None)
    yield home / ".jxl_photo_programs.json"
    c._forget_chosen()


def read(pf):  # noqa: F811
    return json.loads(pf.read_text(encoding="utf-8"))


def write(pf, use=None, **folders):
    """{"libjxl 0.12.0": folder, ...} as the list, `use` as it is."""
    rows = [{"program": k.split("_")[0], "version": v[0], "folder": str(v[1])}
            for k, v in folders.items()]
    pf.write_text(json.dumps({"schema": 1, "programs": rows,
                              "use": {k: str(v) for k, v in (use or {}).items()}},
                             ensure_ascii=False), encoding="utf-8")


def session(env, answers, ui_cls=RecordingUI, **kw):  # noqa: F811
    ui = ui_cls(answers)
    rc = wp._setup_session(ui, env.store, wp._setup_default_args(), probe=fake_probe,
                           python_report=py_ok, process_path="", **kw)
    return rc, ui


def said(ui):
    return "\n".join(ui.output)


def look(env):  # noqa: F811
    return wp._setup_look(env.store, fake_probe, py_ok, "")


# --- Add a folder ------------------------------------------------------------------

def test_add_the_tested_version_lists_it_and_every_question_defaults_to_no(env, pf):  # noqa: F811
    a = libjxl(env.root / "libjxl")
    env.set_path(user=r"C:\keep")
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "a", "setup.folder": str(a),
                            "setup.use": None, "setup.path": None})
    got = read(pf)
    assert got["use"] == {} and len(got["programs"]) == 1
    row = got["programs"][0]
    assert (row["program"], row["version"], row["folder"], row["from"], row["sha256"]) == (
        "libjxl", TESTED["libjxl"], str(a), "folder", None)
    assert [(q, d) for q, d, _p in ui.defaults] == [("setup.use", False), ("setup.path", False)]
    assert env.store.read("user") == (r"C:\keep", 2)
    assert c._programs_data(pf.read_bytes()) == got


@pytest.mark.parametrize("place,want", [
    ("1", {"libjxl"}), ("2", {"masters"}), ("0", set())])
def test_add_and_use_it_and_put_it_on_the_path(env, pf, place, want):  # noqa: F811
    a = libjxl(env.root / "libjxl", "0.12.0")
    env.set_path(user=r"C:\keep")
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "a", "setup.folder": str(a),
                            "setup.confirm": [True, True], "setup.use": True,
                            "setup.place": place, "setup.path": True})
    assert set(read(pf)["use"]) == want
    assert env.store.read("user")[0] == rf"{a};C:\keep"
    # "Not the version this release was tested with": asked, default no.
    assert ui.defaults[0][:2] == ("setup.confirm", False) and "not the version" in ui.defaults[0][2]


def test_add_an_untested_version_refused_by_default(env, pf):  # noqa: F811
    b = env.root / "exif"
    tool(b, "exiftool", "13.70")
    env.set_path(user="")
    session(env, {"setup.main": ["2", "0"], "setup.unit": "a", "setup.folder": str(b),
                  "setup.confirm": None})
    assert not pf.exists()


@pytest.mark.parametrize("unit,make,word", [
    ("1", lambda r: libjxl(r / "x", "0.10.4"), "too old"),
    ("1", lambda r: libjxl(r / "x", "0.13.0", "0.12.0"), "one version"),
    ("1", lambda r: libjxl(r / "li;b"), "cannot be a PATH entry"),
    ("3", lambda r: tool(r / "x", "magick", "Version: ImageMagick 7.1.2-27 Q8 x64").parent, "Q8"),
    ("2", lambda r: tool(r / "x", "exiftool", "12.10").parent, "older than"),
    ("2", lambda r: r / "nothing", "not a folder")])
def test_add_refuses_what_cannot_be_used(env, pf, unit, make, word):  # noqa: F811
    d = make(env.root)
    env.set_path(user="")
    _rc, ui = session(env, {"setup.main": [unit, "0"], "setup.unit": "a",
                            "setup.folder": [str(d), ""]})
    assert word in said(ui) and not pf.exists()


def test_add_refuses_a_folder_named_like_a_variable(env, pf):  # noqa: F811
    env.set_path(user="")
    ui = RecordingUI({})
    d = libjxl(env.root / "%TEMP%")
    assert not wp._setup_add(ui, env.store, wp._diagnose(env.store, fake_probe, ""), "libjxl",
                             fake_probe, folder=d)
    assert "cannot be a PATH entry" in said(ui) and not pf.exists()


def test_add_refuses_a_cmd(env, pf, monkeypatch):  # noqa: F811
    monkeypatch.setattr(wp, "_SETUP_STARTABLE_EXTS", (".exe",))
    d = libjxl(env.root / "shims")
    env.set_path(user="")
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "a",
                            "setup.folder": [str(d), ""]})
    assert "is not an .exe" in said(ui) and not pf.exists()


def test_add_an_exiftool_under_a_japanese_path_takes_the_short_name(env, pf, monkeypatch):  # noqa: F811
    jp, short = env.root / "ツール", env.root / "TOOL~1"
    tool(jp, "exiftool", broken=True)
    tool(short, "exiftool")
    monkeypatch.setattr(wp, "_short_path", lambda p: str(short))
    monkeypatch.setattr(wp, "_ansi_safe", lambda t: "ツール" not in str(t))
    env.set_path(user="")
    session(env, {"setup.main": ["2", "0"], "setup.unit": "a", "setup.folder": str(jp),
                  "setup.confirm": True, "setup.use": True, "setup.path": False})
    assert read(pf)["use"] == {"exiftool": str(short)}


def test_adding_a_folder_again_renews_its_entry(env, pf):  # noqa: F811
    a = libjxl(env.root / "libjxl")
    write(pf, {"libjxl": a}, libjxl_1=("0.12.0", a))
    env.set_path(user="")
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "a",
                            "setup.folder": str(a).upper(), "setup.path": False})
    got = read(pf)
    assert [(r["version"], r["folder"]) for r in got["programs"]] == [(TESTED["libjxl"], str(a))]
    assert got["use"] == {"libjxl": str(a)}
    # Before, the choice was broken, and said so.
    assert "holds" in said(ui).split("is in jxl-photo's list")[0]


def test_a_libjxl_that_fails_the_small_picture_is_not_added(env, pf, monkeypatch):  # noqa: F811
    monkeypatch.setattr(wp, "_tiny_picture_problem", lambda f: "a small test picture comes back "
                                                              "changed")
    a = libjxl(env.root / "libjxl")
    env.set_path(user="")
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "a", "setup.folder": str(a)})
    assert "comes back changed" in said(ui) and not pf.exists()


@pytest.mark.skipif(shutil.which("cjxl") is None, reason="needs libjxl")
def test_the_small_picture_with_real_programs(tmp_path):
    here = Path(shutil.which("cjxl")).parent
    d = tmp_path / "本物 [1] 100%"
    d.mkdir()
    for n in ("cjxl", "djxl"):
        shutil.copy2(here / f"{n}.exe", d)
    assert wp._tiny_picture_problem(d) is None
    # A djxl that writes nothing, and one that cannot run.
    shutil.copy2(here / "jxlinfo.exe", d / "djxl.exe")
    assert "small test picture" in wp._tiny_picture_problem(d) or "fails" in \
        wp._tiny_picture_problem(d)
    (d / "djxl.exe").write_bytes(b"no program")
    assert "djxl" in wp._tiny_picture_problem(d)


# --- Choose --------------------------------------------------------------------------

def _three(env, pf):  # noqa: F811
    a, b, m = all_tools(env.root)
    old, mid = libjxl(env.root / "0.11.2", "0.11.2"), libjxl(env.root / "0.12.0", "0.12.0")
    env.set_path(user=[a, b, m])
    write(pf, libjxl_1=("0.11.2", old), libjxl_2=("0.12.0", mid),
          libjxl_3=("0.12.0", env.root / "gone"))
    return a, old, mid


def test_0_11_2_is_offered_for_masters_only(env, pf):  # noqa: F811
    _a, old, _mid = _three(env, pf)
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "c", "setup.choose": "2",
                            "setup.use": True})
    assert read(pf)["use"] == {"masters": str(old)}
    assert "setup.place" not in ui.asked
    assert "turned photo on its side" in said(ui) and "Level 5" in said(ui) \
        and "stay as they are" in said(ui)
    assert ("setup.use", False) == ui.defaults[0][:2]


def test_the_three_places_of_libjxl(env, pf):  # noqa: F811
    _a, old, mid = _three(env, pf)
    for place, want in (("2", {"masters": str(mid)}), ("1", {"libjxl": str(mid)})):
        session(env, {"setup.main": ["1", "0"], "setup.unit": "c", "setup.choose": "3",
                      "setup.place": place})
        assert read(pf)["use"] == want
    d = read(pf)
    d["use"] = {"masters": str(old)}
    pf.write_text(json.dumps(d), encoding="utf-8")
    session(env, {"setup.main": ["1", "0"], "setup.unit": "c", "setup.choose": "3",
                  "setup.place": "3"})
    assert read(pf)["use"] == {"masters": str(old), "libjxl": str(mid)}
    # Back to "as it comes" for the rest, then for all.
    session(env, {"setup.main": ["1", "0"], "setup.unit": "c", "setup.choose": "1",
                  "setup.place": "3"})
    assert read(pf)["use"] == {"masters": str(old)}
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "c", "setup.choose": "1",
                            "setup.place": "1"})
    assert read(pf)["use"] == {}
    assert f"jxl-photo now runs libjxl {TESTED['libjxl']} (user PATH)" in said(ui)


def test_a_gone_or_broken_entry_is_shown_and_cannot_be_chosen(env, pf):  # noqa: F811
    _a, _old, mid = _three(env, pf)
    libjxl(mid, "0.12.5")
    seen = {}

    class UI(RecordingUI):
        def choose(self, qid, prompt, options, *a, **k):
            seen.setdefault(qid, options)
            return super().choose(qid, prompt, options, *a, **k)
    session(env, {"setup.main": ["1", "0"], "setup.unit": "c", "setup.choose": "0"}, UI)
    rows = seen["setup.choose"]
    assert rows[0][0] == "1" and rows[0][1].startswith(
        f"as it comes: libjxl {TESTED['libjxl']} (user PATH), ")
    assert rows[1][0] == "2" and "for masters only" in rows[1][1]
    assert rows[2][0] == "" and "holds 0.12.5 now" in rows[2][1]
    assert rows[3][0] == "" and "not there now" in rows[3][1]


def test_nothing_in_the_list_says_how_to_add(env, pf):  # noqa: F811
    env.set_path(user=list(all_tools(env.root)))
    _rc, ui = session(env, {"setup.main": ["3", "0"], "setup.unit": "c"})
    assert "[a] adds one" in said(ui) and not pf.exists()


# --- The table, --check, row 22 -----------------------------------------------------

def test_the_table_says_chosen_and_what_the_path_has(env, pf, capsys):  # noqa: F811
    a, old, _mid = _three(env, pf)
    d = read(pf)
    d["use"] = {"masters": str(old)}
    pf.write_text(json.dumps(d), encoding="utf-8")
    assert wp._setup_check(env.store, fake_probe, py_ok, "") == 0
    out = capsys.readouterr().out
    assert "libjxl for masters (TIFF to JXL)" in out and "libjxl for everything else" in out
    line = next(x for x in out.splitlines() if x.strip().startswith("libjxl for masters"))
    assert "0.11.2" in line and str(old) in line and "chosen" in line and line.endswith("OK")
    assert f"Other programs run libjxl {TESTED['libjxl']} from the PATH: {a}." in out
    assert "Everything works." in out


@pytest.mark.parametrize("use", ["gone", "old for all", "file"])
def test_check_reports_a_choice_that_cannot_run(env, pf, capsys, use):  # noqa: F811
    _a, old, _mid = _three(env, pf)
    d = read(pf)
    d["use"] = {"libjxl": str(env.root / "gone" if use == "gone" else old)}
    pf.write_text(json.dumps(d) if use != "file" else "{cut", encoding="utf-8")
    before = pf.read_bytes()
    assert wp._setup_check(env.store, fake_probe, py_ok, "") == 1
    out = capsys.readouterr().out
    assert "ERROR" in out and "does not start" in out
    assert pf.read_bytes() == before


def test_chosen_tools_are_not_missing_from_the_path(env, pf, capsys):  # noqa: F811
    a, b, m = all_tools(env.root)
    env.set_path(user="")
    write(pf, {"libjxl": a, "exiftool": b, "magick": m}, libjxl_1=(TESTED["libjxl"], a),
          exiftool_1=(TESTED["exiftool"], b), magick_1=(TESTED["magick"], m))
    assert wp._setup_check(env.store, fake_probe, py_ok, "") == 0
    out = capsys.readouterr().out
    assert "Everything works." in out and "Other programs find no ExifTool on the PATH" in out
    assert "MISSING" not in out
    # Masters alone: the other three scripts still need one.
    write(pf, {"masters": a, "exiftool": b}, libjxl_1=(TESTED["libjxl"], a),
          exiftool_1=(TESTED["exiftool"], b))
    assert wp._setup_check(env.store, fake_probe, py_ok, "") == 1


# --- PATH on and off ------------------------------------------------------------------

def test_put_a_version_of_the_list_on_the_path(env, pf):  # noqa: F811
    _a, old, mid = _three(env, pf)
    before = env.store.read("user")[0]
    session(env, {"setup.main": ["1", "0"], "setup.unit": "p", "setup.choose": "2",
                  "setup.confirm": [True, True], "setup.remove_old": False})
    assert env.store.read("user")[0] == f"{mid};{before}"
    assert read(pf)["use"] == {}


def test_off_the_path_with_another_copy_behind(env, pf):  # noqa: F811
    a, b, m = all_tools(env.root)
    second = libjxl(env.root / "second", "0.12.0")
    env.set_path(user=[a, b, m, second])
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": ["r", "1"],
                            "setup.confirm": True})
    assert f"Other programs then run libjxl 0.12.0 from {second}." in said(ui)
    assert "jxl-photo itself runs libjxl from the PATH" in said(ui)
    assert str(a) not in env.store.read("user")[0]


def test_off_the_path_with_none_behind_names_who_looks_there(env, pf):  # noqa: F811
    a, b, m = all_tools(env.root)
    tool(b, "other")
    write(pf, {"exiftool": b}, exiftool_1=(TESTED["exiftool"], b))
    env.set_path(user=[a, b, m])
    before = env.store.read("user")
    _rc, ui = session(env, {"setup.main": ["2", "0"], "setup.unit": ["r", "1"],
                            "setup.confirm": None})
    text = said(ui)
    assert "No ExifTool is on the PATH then" in text and "tiff-workflow" in text \
        and "photo-origin-tag" in text and "any other program of yours" in text
    assert "jxl-photo itself runs" not in text          # it has its own choice
    assert "other.cmd" in text                          # what else leaves with it
    assert ("setup.confirm", False) == ui.defaults[-1][:2]
    assert env.store.read("user") == before


# --- Out of the list -------------------------------------------------------------------

def test_take_a_version_out_of_the_list_deletes_no_file(env, pf):  # noqa: F811
    _a, old, _mid = _three(env, pf)
    files = sorted(p.name for p in old.iterdir())
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "x", "setup.forget": "1"})
    assert len(read(pf)["programs"]) == 2 and sorted(p.name for p in old.iterdir()) == files
    assert f"No file was deleted: {old}" in said(ui)


@pytest.mark.parametrize("yes", [None, True])
def test_take_out_the_version_in_use(env, pf, yes):  # noqa: F811
    a, _old, mid = _three(env, pf)
    d = read(pf)
    d["use"] = {"libjxl": str(mid), "masters": str(mid)}
    pf.write_text(json.dumps(d), encoding="utf-8")
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "x", "setup.forget": "2",
                            "setup.confirm": yes})
    assert f"Without it, it runs libjxl {TESTED['libjxl']} (user PATH), {a}" in said(ui)
    assert ("setup.confirm", False) == ui.defaults[-1][:2]
    got = read(pf)
    assert (got["use"] == {} and len(got["programs"]) == 2) if yes else got == d


# --- The file --------------------------------------------------------------------------

def test_a_file_changed_meanwhile_is_not_written_over(env, pf):  # noqa: F811
    _a, old, mid = _three(env, pf)

    class UI(RecordingUI):
        def choose(self, qid, *a, **k):
            if qid == "setup.forget":        # the window chooses something now
                d = read(pf)
                d["use"] = {"masters": str(old)}
                pf.write_text(json.dumps(d), encoding="utf-8")
            return super().choose(qid, *a, **k)
    _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "x", "setup.forget": "2"}, UI)
    got = read(pf)
    assert got["use"] == {"masters": str(old)} and len(got["programs"]) == 3
    assert "changed meanwhile" in said(ui) and "nothing was written" in said(ui)


def test_two_writers_at_once_never_lose_an_entry(env, pf, monkeypatch):  # noqa: F811
    """Each adds its own row over what it read; the one that comes second is
    told, reads again and adds it then."""
    errors = []
    temp = env.root / "temp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))

    def writer(i):
        for _ in range(200):
            prog = wp._programs_now()
            row = {"program": "exiftool", "version": "13.59", "folder": rf"C:\t{i}"}
            why = wp._write_programs_file(prog, dict(prog.data,
                                                     programs=prog.data["programs"] + [row]))
            if not why:
                return
            if "meanwhile" not in why:
                errors.append(why)
                return
        errors.append("never written")
    threads = [threading.Thread(target=writer, args=(i,)) for i in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    assert {r["folder"] for r in read(pf)["programs"]} == {rf"C:\t{i}" for i in range(8)}
    assert [p.name for p in pf.parent.iterdir()] == [pf.name]
    assert not list(temp.iterdir())         # the lock went too


@pytest.mark.parametrize("yes", [None, True])
def test_an_unreadable_file_starts_a_new_one_only_when_told(env, pf, yes):  # noqa: F811
    env.set_path(user=list(all_tools(env.root)))
    pf.write_text("{cut", encoding="utf-8")
    _rc, ui = session(env, {"setup.main": ["f", "0"], "setup.new_list": yes})
    if yes:
        assert read(pf) == {"schema": 1, "programs": [], "use": {}}
        assert pf.with_name(pf.name + ".bak").read_text(encoding="utf-8") == "{cut"
    else:
        assert pf.read_text(encoding="utf-8") == "{cut" and len(list(pf.parent.iterdir())) == 1
    assert ("setup.new_list", False) == ui.defaults[0][:2]


def test_a_read_only_file_is_said(env, pf):  # noqa: F811
    _a, _old, _mid = _three(env, pf)
    before = pf.read_bytes()
    os.chmod(pf, 0o444)
    try:
        _rc, ui = session(env, {"setup.main": ["1", "0"], "setup.unit": "x",
                                "setup.forget": "1"})
        assert "nothing was written" in said(ui) and pf.read_bytes() == before
    finally:
        os.chmod(pf, 0o666)


def test_with_an_empty_variable_nothing_can_be_chosen(env, pf, monkeypatch):  # noqa: F811
    monkeypatch.setenv("JXLPHOTO_PROGRAMS", "")
    env.set_path(user=list(all_tools(env.root)))
    _rc, ui = session(env, {"setup.main": ["1", "1", "0"], "setup.unit": ["a", "c"]})
    assert said(ui).count("nothing can be chosen here") == 2 and not pf.exists()


def test_the_file_beside_the_scripts_comes_first(env, pf):  # noqa: F811
    a, _b, _m = all_tools(env.root)
    env.set_path(user="")
    wp.SCRIPT_DIR.mkdir()
    beside = wp.SCRIPT_DIR / pf.name
    write(beside)
    write(pf)
    before = pf.read_bytes()
    session(env, {"setup.main": ["1", "0"], "setup.unit": "a", "setup.folder": str(a),
                  "setup.use": False, "setup.path": False})
    assert len(read(beside)["programs"]) == 1 and pf.read_bytes() == before


def test_row9_an_updated_exiftool_is_written_down(env, pf, capsys):  # noqa: F811
    a, b, m = all_tools(env.root)
    env.set_path(user=[a, b, m])
    write(pf, {"exiftool": b}, exiftool_1=("13.40", b), magick_1=(TESTED["magick"], b))
    assert wp._setup_check(env.store, fake_probe, py_ok, "") == 0
    assert read(pf)["programs"][0]["version"] == "13.40"        # --check writes nothing
    _rc, ui = session(env, {"setup.main": "0"})
    assert read(pf)["programs"][0]["version"] == TESTED["exiftool"]
    assert "it was 13.40" in said(ui)


# --- The Windows program --------------------------------------------------------------

@pytest.fixture
def frozen(env, pf, monkeypatch):  # noqa: F811
    """jxl-photo.exe: its own tools first in the process's PATH."""
    app = env.root / "jxl-photo 本"
    a, b, m = all_tools(app / "tools")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(app / "jxl-photo.exe"))
    monkeypatch.setenv("PATH", os.pathsep.join(map(str, (a, b, m, r"C:\elsewhere"))))
    return app


def exe_session(env, answers):  # noqa: F811
    def never(*a, **k):
        raise AssertionError("the Windows program started pip or a Python")
    ui = RecordingUI(answers)
    options = {}
    real = ui.choose
    ui.choose = lambda qid, prompt, opts, *a, **k: (options.setdefault(qid, [o[0] for o in opts]),
                                                    real(qid, prompt, opts, *a, **k))[1]
    wp._setup_session(ui, env.store, wp._setup_default_args(), probe=fake_probe,
                      python_report=never, pip_run=never)
    return ui, options


def test_the_windows_program_opens_with_its_own_tools(env, pf, frozen, capsys):  # noqa: F811
    env.set_path(user="", system=r"C:\s")
    ui, options = exe_session(env, {"setup.main": "0"})
    assert "Everything works." in said(ui)
    assert "p" not in options["setup.main"] and "f" not in options["setup.main"]
    report, _prog, runs, py, _f = wp._setup_look(env.store, fake_probe)
    assert py is None and {r.source for r in runs} == {"its own"}
    assert all(r.folder.startswith(str(frozen)) for r in runs)


def test_the_windows_program_s_exiftool_from_its_copy_elsewhere(env, pf, frozen,  # noqa: F811
                                                                  monkeypatch):
    """The launcher copies ExifTool to %LOCALAPPDATA% when the program stands
    in a folder ExifTool cannot read: still its own."""
    a, m = frozen / "tools" / "libjxl", frozen / "tools" / "magick"
    b = env.root / "AppData" / "exiftool-13.59"
    tool(b, "exiftool")
    other = env.root / "other"
    tool(other, "exiftool", "12.80")
    monkeypatch.setenv("PATH", os.pathsep.join(map(str, (a, b, m, other))))
    env.set_path(user="")
    _r, _p, runs, _py, findings = wp._setup_look(env.store, fake_probe)
    assert {r.unit: (r.source, r.folder) for r in runs}["exiftool"] == ("its own", str(b))
    assert not findings


def test_the_windows_program_chooses_and_goes_back(env, pf, frozen):  # noqa: F811
    old = libjxl(env.root / "0.11.2", "0.11.2")
    env.set_path(user="")
    exe_session(env, {"setup.main": ["1", "0"], "setup.unit": "a", "setup.folder": str(old),
                      "setup.confirm": True, "setup.use": True, "setup.path": False})
    assert read(pf)["use"] == {"masters": str(old)}
    ui, _o = exe_session(env, {"setup.main": ["1", "0"], "setup.unit": "c", "setup.choose": "1",
                               "setup.place": "1"})
    assert read(pf)["use"] == {} and "(its own)" in said(ui)


def test_the_windows_program_never_edits_the_system_path(env, pf, frozen, monkeypatch):  # noqa: F811
    old = libjxl(env.root / "sys")
    env.set_path(user="", system=str(old))
    monkeypatch.setattr(wp, "_run_elevated", lambda *a, **k: 1 / 0)
    ui, _o = exe_session(env, {"setup.main": ["1", "0"], "setup.unit": ["r", "1"]})
    assert "environment variables" in said(ui) and env.store.read("system")[0] == str(old)
    assert not wp._elevated_system_path_edit(env.store, "x", None, None, "t", say=ui.line)


def test_the_windows_program_says_its_own_tool_is_gone(env, pf, frozen):  # noqa: F811
    shutil.rmtree(frozen / "tools" / "exiftool")
    env.set_path(user="")
    _r, _p, _runs, _py, findings = wp._setup_look(env.store, fake_probe)
    assert [(f.code, f.severity, f.unit) for f in findings] == [("OWN_TOOL", "error", "exiftool")]
    assert "Unzip the program again" in findings[0].message


def test_setup_main_opens_in_the_windows_program(env, pf, frozen, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(wp, "_probe", fake_probe)
    env.set_path(user="")
    assert wp._setup_main(["--check"]) in (0, 1)
    out = capsys.readouterr().out
    assert "its own" in out and "Python packages" not in out
    # The elevated step is the Python version's alone.
    monkeypatch.setattr(wp, "_apply_system_path_plan", lambda *a: 1 / 0)
    assert wp._setup_main(["--check", "--apply-system-path", "x", "--sha256", "y"]) in (0, 1)


# --- Through the real program ----------------------------------------------------------

def test_a_choice_made_in_the_setup_is_what_a_run_obeys(tmp_path):
    """The real setup by its real console questions (a pipe), then the encoder:
    one file, two programs."""
    here = shutil.which("cjxl")
    old = Path(here).parent.parent / "0.11.2" if here else None
    if not old or not (old / "cjxl.exe").is_file() or not shutil.which("exiftool"):
        pytest.skip("LOUD: no libjxl 0.11.2 beside the installed one: NOT tested on this PC")
    from test_programs_r131_run import World, maker
    w = World(tmp_path / "写真 [1] 5%")
    d = w.libjxl("版 [2]", "0.11.2")
    store = w.root / "store.json"
    store.write_text(json.dumps({"user": {"value": os.environ["PATH"], "type": 2}}),
                     encoding="utf-8")
    env_ = {"JXLPHOTO_SETUP_PATH_STORE": store, "LOCALAPPDATA": w.root / "local",
            "PYTHON_MANAGER_AUTOMATIC_INSTALL": "false"}
    r = w.run("jxl_photo.py", "setup", env=env_,
              stdin=f"1\na\n{d}\ny\ny\nn\n0\n")
    assert r.returncode == 0, r.said
    assert json.loads(w.file.read_text(encoding="utf-8"))["use"] == {"masters": str(d)}, r.said
    assert json.loads(store.read_text(encoding="utf-8"))["user"]["value"] == os.environ["PATH"]
    r = w.encode()
    assert r.returncode == 0 and maker(w.made()[0]) == "0.11.2", r.said
    r = w.run("jxl_photo.py", "setup", "--check", env=env_)
    assert r.returncode == 0 and "libjxl for masters" in r.said, r.said
