"""The blocks of the suite: which.py names the tests a change touches, and all of them when unsure;
the quick list is made from the last whole run (_times.py), never by hand."""
import re
import subprocess
import sys
from pathlib import Path

import _kept_bytecode
import _times
import pytest
import which

REPO = Path(__file__).resolve().parent.parent
TESTS = REPO / "tests"


@pytest.mark.parametrize("files", [
    ["jxl_photo_common.py"], ["tests/conftest.py"], ["tests/_script_host.py"], ["tests/_kept_bytecode.py"],
    ["a_new_script.py"], ["C:/elsewhere/jxl_photo.py"], ["tests/fixtures/nobody_" "names_it.bin"],
    ["docs/modes.md", "jxl_photo_common.py"]])
def test_unsure_is_all(files):
    assert which.which(files) is None


def test_a_test_file_names_itself_and_a_helper_its_users():
    assert which.which(["tests/test_which.py"]) == ["test_which.py"]
    got = which.which(["tests/_r128_helpers.py"])
    assert "test_crossfix_r128_master_not_replaced.py" in got and "test_which.py" in got
    # a helper used only through another file
    users = [p.name for p in TESTS.glob("test_*.py") if "_icc_fixtures" in p.read_text(encoding="utf-8")]
    assert users and set(users) <= set(which.which(["tests/_icc_fixtures.py"]))


@pytest.mark.parametrize("script", which.BACKENDS)
def test_a_script_reaches_every_file_that_names_it_and_the_wrapper_s(script):
    got = set(which.which([f"{script}.py"]))
    assert set(which.which(["jxl_photo.py"])) <= got
    assert "test_settings_doc.py" in got          # through tools/settings_doc.py
    for p in TESTS.glob("test_*.py"):
        if script in p.read_text(encoding="utf-8"):
            assert p.name in got, p.name


def test_a_script_reaches_the_window_that_works_with_it():
    """The first of the two rules: these never name the script they run."""
    for script in (*which.BACKENDS, which.WRAPPER):
        assert {"test_gui_pages.py", "test_gui_make.py", "test_gui_held.py", "test_gui_aside_page.py",
                "test_gui_command.py"} <= set(which.which([f"{script}.py"])), script


def test_a_helper_program_of_the_window_counts_as_its_engine():
    """The second: the leftover of a killed conversion (29 December 2026) was in gui/probe.py, and
    test_gui_pages.py, which alone found it, does not name that file."""
    engine = set(which.which(["gui/engine.py"]))
    assert "test_gui_pages.py" in engine and len(engine) > 40
    for helper in ("probe", "where", "photos_of", "masters_of", "share", "jxlhead"):
        assert engine <= set(which.which([f"gui/{helper}.py"])), helper


def test_a_part_of_the_window_names_its_own_tests():
    parts = {p.stem for p in (REPO / "gui").glob("*.py")} - {"__init__"}
    imports = {p.name: set(re.findall(r"\w+", " ".join(re.findall(
        r"^from gui import (.*)", p.read_text(encoding="utf-8"), re.M)))) for p in TESTS.glob("test_*.py")}
    for part in sorted(parts):
        got = which.which([f"gui/{part}.py"])
        assert got, part                                    # never none: that would look like "nothing to run"
        for name, its in imports.items():
            if name.startswith(f"test_gui_{part}") or part in its:
                assert name in got, (part, name)
    assert len(which.which(["gui/care.py"])) < 20           # and it is worth asking
    window = {f"{n}" for n in which.part("window")} | set(which.part("tagging"))
    assert window <= set(which.which(["gui/nobody_" "knows.txt"]))
    assert {"test_gui_care.py", "test_gui_page.py", "test_gui_japanese.py"} <= set(which.which(["gui/web/care.js"]))


def test_the_parts_are_the_whole():
    names = [n for p in ("scripts", "window", "tagging") for n in which.part(p)]
    assert len(names) == len(set(names)) and set(names) == {p.name for p in TESTS.glob("test_*.py")}


def test_documents_and_an_absolute_path():
    assert "test_docs_structure.py" in which.which(["docs/modes.md"])
    assert which.which([str(TESTS / "test_which.py")]) == ["test_which.py"]


def test_the_command_line(capsys, monkeypatch):
    def said(*argv):
        assert which.main(list(argv)) == 0
        return capsys.readouterr().out
    assert which.main([]) == 2
    capsys.readouterr()
    assert said("jxl_photo_common.py") == "tests\n"
    assert said("tests/test_which.py") == "tests/test_which.py\n"
    assert said("--part", "tagging").split() == [f"tests/{n}" for n in which.part("tagging")]
    # The guards read every source and name none: they come with every change of the code (a search nobody listed, in gui/see.py).
    got = said("gui/see.py").split()
    assert "tests/test_gui_see.py" in got and "tests/test_gui_aside.py::test_no_other_search_of_the_window_goes_through_folders" in got
    got = said("gui/aside.py").split()
    assert "tests/test_gui_aside.py" in got and not [x for x in got if x.startswith("tests/test_gui_aside.py::")]
    # Nothing (it knows) has changed: never an empty line, with which pytest runs everything.
    assert said("LICENSE") == "tests\n--quick\n"
    asked = []
    monkeypatch.setattr(which.subprocess, "run", lambda args, **k: asked.append(args[3:]) or subprocess.CompletedProcess(
        args, 0, b" M gui/care.py\0?? a new \xc3\xa9.md\0" if "status" in args else b"docs/modes.md\0"))
    assert which._changed("") == ["gui/care.py", "a new é.md"] and which._changed("HEAD~3")[-1] == "docs/modes.md"


# ---------------------------------------------------------------- the quick list

def test_the_quick_list_is_made_of_the_times():
    f = "tests/test_{}.py".format
    own = {f("a") + "::x": .1, f("a") + "::y[1]": .2, f("a") + "::y[2]": 5, f("a") + "::z[1]": .1, f("a") + "::z[2]": .1,
           f("a") + "::T::m": .3, f("b") + "::one": .9, f("b") + "::two[a::b]": .1, f("c") + "::slow": 1.0, f("which") + "::slow": 9}
    times = {**{k: (v, 0) for k, v in own.items()}, f("b") + "::page": (.1, 4), f("c") + "::library": (.1, 60)}
    assert which.quick(times, always=(f("which"), f("c") + "::guard")) == [
        f("which"), f("c") + "::guard", f("a") + "::T::m", f("a") + "::x", f("a") + "::y[1]", f("a") + "::z", f("b")]


def test_the_quick_list_has_no_names_of_photos():
    t = which.NAMED_BY_PHOTOS
    assert which.quick({t + "[my photo.jpg]": (.1, 0), t.split("::")[0] + "::other": (.1, 0)}, always=()) == [t.split("::")[0] + "::other"]
    assert t not in (REPO / which.QUICK).read_text(encoding="utf-8")


def test_the_quick_run_takes_what_the_list_names():
    import conftest
    wanted = {"tests/a.py", "tests/b.py::f", "tests/b.py::T::m", "tests/b.py::g[1::2 [x]]"}
    yes = ("tests/a.py::any[1]", "tests/b.py::f", "tests/b.py::f[é]", "tests/b.py::T::m[0]", "tests/b.py::g[1::2 [x]]")
    no = ("tests/b.py::g[2]", "tests/b.py::g", "tests/b.py::ff", "tests/b.py::m", "tests/c.py::f")
    assert all(conftest._is_quick(t, wanted) for t in yes) and not any(conftest._is_quick(t, wanted) for t in no)


def test_the_quick_list_names_tests_that_are_there():
    """A test renamed or taken out leaves tests/quick.txt too: `python tests/which.py --make-quick`
    after the next whole run."""
    import ast
    names, wanted = {}, (REPO / which.QUICK).read_text(encoding="utf-8").splitlines()
    assert len(wanted) > 100 and len(set(wanted)) == len(wanted) and set(which.ALWAYS) <= set(wanted)
    for q in wanted:
        file, *path = q.split("::")
        assert (REPO / file).is_file(), q
        if file not in names:
            names[file] = {n.name for n in ast.walk(ast.parse((REPO / file).read_text(encoding="utf-8")))
                           if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        for part in path[:1] if path and "[" in path[0] else path[:2]:
            assert part.split("[")[0] in names[file], q


def test_a_run_of_some_files_changes_the_times_of_these_only():
    was = {"tests/a.py::x": 1.0, "tests/a.py::gone": 2.0, "tests/a.py::red": 3.0, "tests/b.py::y": 4.0}
    took, seen = {"tests/a.py::x": 1.5, "tests/a.py::new": .1}, {"tests/a.py::x", "tests/a.py::new", "tests/a.py::red"}
    assert _times.joined(was, took, seen) == {"tests/a.py::x": 1.5, "tests/a.py::new": .1, "tests/a.py::red": 3.0, "tests/b.py::y": 4.0}


def test_the_times_are_written_and_read(tmp_path):
    f, times = tmp_path / "times.txt", {"tests/a.py::x[\\u5199 [b] 5%\\t]": (.25, 0), "tests/a.py::a b": (61.0, 7.5)}
    _times.write(times, f)
    assert _times.read(f) == times and _times.read(tmp_path / "none") == {}
    assert [p.name for p in tmp_path.iterdir()] == ["times.txt"]


def test_what_a_file_shares_is_told_with_each_test_that_needs_it(tmp_path):
    """The first one pays for it; its own time is without it. The second one's line says it too."""
    (tmp_path / "conftest.py").write_text(f"import sys\nsys.path.insert(0, {str(TESTS)!r})\nimport _times\n_times._TESTS = __import__('pathlib').Path(__file__).parent\n"
                                          "_times.FILE = _times._TESTS / 'times.txt'\ndef pytest_configure(config):\n    config.pluginmanager.register(_times.Shared())\n"
                                          "    config.pluginmanager.register(_times.Times(config))\n", encoding="utf-8")
    (tmp_path / "test_x.py").write_text("import pytest, time\n@pytest.fixture(scope='module')\ndef lib():\n    time.sleep(.6)\n@pytest.fixture\ndef own():\n    time.sleep(.2)\n"
                                        "def test_a(lib, own): pass\ndef test_b(lib): pass\ndef test_c(): pass\ndef test_red(lib): assert 0\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(tmp_path), str(tmp_path / "test_x.py")],
                       cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", errors="replace")
    got = {t.split("::")[1]: x for t, x in _times.read(tmp_path / "times.txt").items()}
    assert set(got) == {"test_a", "test_b", "test_c"} and "the 3 longest of 3 tests" in r.stdout, r.stdout + r.stderr
    assert .2 <= got["test_a"][0] < .6 <= got["test_a"][1] and got["test_b"][0] < .2 and got["test_b"][1] >= .6 and got["test_c"][1] == 0, got


@pytest.mark.parametrize("args, noted", [
    (["tests"], True), (["tests/test_which.py"], True), (["tests/test_which.py::test_unsure_is_all"], False),
    (["tests", "-k", "x"], False), (["tests", "-m", "x"], False), (["tests", "--quick"], False)])
def test_a_run_of_single_tests_is_not_noted(args, noted, monkeypatch):
    import types
    monkeypatch.delenv("JXLPHOTO_TESTS_OWN_PROCESS", raising=False)
    config = types.SimpleNamespace(rootpath=REPO, args=[a for a in args if a[:4] == "test"], option=types.SimpleNamespace(
        keyword="x" if "-k" in args else "", markexpr="x" if "-m" in args else "",
        quick="--quick" in args))
    assert _times.Times(config).noted is noted
    monkeypatch.setenv("JXLPHOTO_TESTS_OWN_PROCESS", "1")
    assert not _times.Times(config).noted


def test_a_run_is_noted_by_the_same_names_wherever_it_starts():
    import types
    for root, name in ((REPO, "tests/test_x.py::a"), (TESTS, "test_x.py::a")):
        t = _times.Times(types.SimpleNamespace(rootpath=root, args=["tests"], option=types.SimpleNamespace(keyword="", markexpr="")))
        t.pytest_runtest_logreport(types.SimpleNamespace(nodeid=name, duration=1.5, outcome="passed"))
        t.pytest_runtest_logreport(types.SimpleNamespace(nodeid=name, duration=.5, outcome="passed"))
        assert t.took == {"tests/test_x.py::a": 2.0}
    assert not _times.Times(types.SimpleNamespace(rootpath=REPO / "docs", args=["x"], option=types.SimpleNamespace(keyword="", markexpr=""))).noted


def test_the_words_of_a_node_are_those_of_python():
    """conftest.py answers for ast.get_source_segment, with the lines split once."""
    import ast

    import conftest
    assert ast.get_source_segment is conftest._segment
    src = (REPO / "jxl_photo_common.py").read_text(encoding="utf-8")
    nodes = [n for n in ast.walk(ast.parse(src)) if hasattr(n, "lineno")][::997]
    assert len(nodes) > 40 and any(n.end_lineno > n.lineno + 1 for n in nodes)
    for n in nodes:
        assert conftest._segment(src, n) == conftest._plain_segment(src, n)
    odd = "a = 'é\x0c'  # \x0b\u2028 no end of a line\r\nb = (1,\r  'ü',\n 3)\n" + "c = 1\n" * 9000
    for n in ast.walk(ast.parse(odd)):
        if getattr(n, "lineno", 9) < 6:
            assert conftest._segment(odd, n) == conftest._plain_segment(odd, n)


# ------------------------------------------------- the bytecode that is taken along

def test_a_changed_script_never_runs_as_its_old_self(tmp_path):
    """The kept bytecode goes by the content: the same size in the same second makes no difference."""
    import os
    f = tmp_path / "one.py"
    f.write_text("x = 'was'\n", encoding="utf-8")
    _kept_bytecode.keep(f)
    kept, date = next((tmp_path / "__pycache__").iterdir()), f.stat().st_mtime_ns
    first = kept.read_bytes()
    (tmp_path / "go.py").write_text(_kept_bytecode.RUN + "import sys\nrun_script(sys.argv[1])\n", encoding="utf-8")
    f.write_text("x = 'new'\nprint(x, __name__, __file__)\n", encoding="utf-8")
    os.utime(f, ns=(date, date))
    r = subprocess.run([sys.executable, "-B", str(tmp_path / "go.py"), str(f)], capture_output=True, text=True)
    assert r.stdout.split() == ["new", "__main__", str(f)], r.stderr
    _kept_bytecode.keep(f)
    assert kept.read_bytes() != first


def test_scripts_run_from_their_kept_bytecode(tmp_path):
    """RUN takes the kept bytecode when it is of these very bytes: planted here, it is what runs."""
    import marshal
    f = tmp_path / "one.py"
    f.write_text("print('the source')\n", encoding="utf-8")
    _kept_bytecode.keep(f)
    kept = next((tmp_path / "__pycache__").iterdir())
    kept.write_bytes(kept.read_bytes()[:16] + marshal.dumps(compile("print('kept')", str(f), "exec")))
    (tmp_path / "go.py").write_text(_kept_bytecode.RUN + "import sys\nrun_script(sys.argv[1])\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(tmp_path / "go.py"), str(f)], capture_output=True, text=True)
    assert r.stdout == "kept\n", r.stderr


def test_a_folder_of_scripts_of_its_own(tmp_path):
    from gui import toolkit
    assert _kept_bytecode.copy_scripts(tmp_path) == tmp_path
    assert _kept_bytecode.names_in(tmp_path) == set(toolkit.SCRIPTS)
    for n in toolkit.SCRIPTS:
        assert (tmp_path / n).read_bytes() == (REPO / n).read_bytes()
    assert len(list((tmp_path / "__pycache__").iterdir())) == len(toolkit.SCRIPTS)
    # What a program leaves there beside our own is still seen.
    (tmp_path / "__pycache__" / "left.pyc").write_bytes(b"")
    (tmp_path / "log.txt").write_bytes(b"")
    assert _kept_bytecode.names_in(tmp_path) == {*toolkit.SCRIPTS, "log.txt", "__pycache__/left.pyc"}


def test_the_names_end_as_git_bash_needs_them():
    """With CRLF, $(python tests/which.py --part scripts) gave pytest names with a CR at their end: no tests ran, exit 0 in a pipe."""
    out = subprocess.run([sys.executable, "-B", str(TESTS / "which.py"), "--part", "tagging"], capture_output=True).stdout
    assert out.startswith(b"tests/test_") and out.endswith(b".py\n") and b"\r" not in out
