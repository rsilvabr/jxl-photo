#!/usr/bin/env python3
"""Round 131, commit 5: `setup --json`, the door for the window (plan, section
8). The functions are the menus' own; what is tested here is the door: every
action, and that no answer, a broken one or a closed pipe changes nothing."""

import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_programs_r131_setup import pf, read, write  # noqa: E402,F401
from test_setup_tools import (  # noqa: E402,F401
    TESTED, WINDOWS, _fake_tools_are_startable, all_tools, env, fake_probe, libjxl, tool, wp)

pytestmark = pytest.mark.skipif(not WINDOWS, reason="the setup's PATH model is Windows'")


def do(env, action, name=None, value=None, answers=b"", probe=fake_probe):  # noqa: F811
    """(what came out, changed): `answers` a list of answers or raw bytes."""
    if isinstance(answers, list):
        answers = b"".join(json.dumps({"answer": a}).encode() + b"\n" for a in answers)
    out = io.StringIO()
    ui = wp.JsonLinesUI(io.BytesIO(answers), out)
    changed = wp._setup_do(ui, env.store, wp._setup_default_args(), action, name,
                           None if value is None else str(value), probe)
    return [json.loads(x) for x in out.getvalue().splitlines()], changed


def state(env, pf):  # noqa: F811
    return (pf.read_bytes() if pf.exists() else None, env.store.read("user"),
            env.store.read("system"))


@pytest.fixture
def two(env, pf):  # noqa: F811
    a, b, m = all_tools(env.root)
    old, mid = libjxl(env.root / "0.11.2", "0.11.2"), libjxl(env.root / "0.12.0", "0.12.0")
    env.set_path(user=[a, b, m])
    write(pf, {"exiftool": b}, libjxl_1=("0.11.2", old), libjxl_2=("0.12.0", mid),
          exiftool_1=(TESTED["exiftool"], b))
    return a, b, old, mid


# --- What it says ---------------------------------------------------------------------

def test_the_one_object(env, pf, two, monkeypatch):  # noqa: F811
    a, b, old, mid = two
    d = read(pf)
    d["use"]["masters"] = str(old)
    pf.write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setattr(wp, "_thumbnail_handler", lambda: wp._JXL_THUMB_CLSID.lower())
    monkeypatch.setattr(wp, "_jxl_thumb_dll_version", lambda: "0.2.3")
    got = json.loads(json.dumps(wp._setup_json(env.store, fake_probe)))
    runs = {r["place"]: r for r in got["runs"]}
    assert [r["from"] for r in got["runs"]] == ["chosen", "path", "chosen", "path"]
    assert runs["masters"]["version"] == "0.11.2" and runs["masters"]["folder"] == str(old)
    assert runs["libjxl"]["folder"] == str(a) and got["path"]["libjxl"]["folder"] == str(a)
    assert got["masters"] == {"libjxl": "0.11.2", "distance_floor": 0.01}
    rows = {(r["program"], r["version"]): r for r in got["list"]}
    assert rows["libjxl", "0.11.2"]["masters_only"] and rows["libjxl", "0.11.2"]["in_use"] == [
        "masters"]
    assert not rows["libjxl", "0.12.0"]["masters_only"] and rows["libjxl", "0.12.0"]["ok"]
    assert got["thumbnails"] == {"program": "jxl-thumb", "version": "0.2.3"}
    assert got["file"] == str(pf) and got["file_problem"] == "" and got["missing"] == []
    assert got["tested"]["libjxl"]["version"] == TESTED["libjxl"]


def test_the_one_object_of_a_broken_choice(env, pf, two):  # noqa: F811
    shutil.rmtree(two[1])
    got = wp._setup_json(env.store, fake_probe)
    bad = next(r for r in got["runs"] if r["place"] == "exiftool")
    assert bad["ok"] is False and "not there now" in bad["why"]
    assert any(f["code"] == "CHOSEN" and f["severity"] == "error" for f in got["findings"])
    pf.write_text("{cut", encoding="utf-8")
    got = wp._setup_json(env.store, fake_probe)
    assert got["file_problem"] and got["findings"][0]["code"] == "PROGRAMS_FILE"


# --- Every action, with its answers -----------------------------------------------------

def test_use_and_as_it_comes(env, pf, two):  # noqa: F811
    _a, b, old, mid = two
    out, changed = do(env, "use", "masters", old, [True])
    assert changed and read(pf)["use"] == {"exiftool": str(b), "masters": str(old)}
    asked = [x for x in out if "ask" in x]
    assert asked == [{"ask": "setup.use", "kind": "confirm", "default": False,
                      "text": "Use libjxl 0.11.2 for masters?"}]
    assert any("Level 5" in x.get("say", "") for x in out)
    out, changed = do(env, "use", "libjxl", mid)
    assert changed and not [x for x in out if "ask" in x]
    assert read(pf)["use"]["libjxl"] == str(mid) and read(pf)["use"]["masters"] == str(old)
    assert do(env, "as-it-comes", "masters")[1] and "masters" not in read(pf)["use"]
    assert do(env, "as-it-comes", "libjxl")[1] and read(pf)["use"] == {"exiftool": str(b)}
    assert not do(env, "as-it-comes", "libjxl")[1]              # it is that way already


@pytest.mark.parametrize("place,which,word", [
    ("libjxl", "old", "masters only"), ("libjxl", "none", "not in jxl-photo's list"),
    ("masters", "gone", "not there now")])
def test_use_refuses(env, pf, two, place, which, word):  # noqa: F811
    _a, _b, old, mid = two
    if which == "gone":
        shutil.rmtree(mid)
    before = state(env, pf)
    out, changed = do(env, "use", place,
                      {"old": old, "none": env.root / "x", "gone": mid}[which], [True] * 5)
    assert not changed and state(env, pf) == before
    assert any(x.get("kind") == "warning" and word in x["say"] for x in out), out


def test_add_forget_path_on_and_off(env, pf, two):  # noqa: F811
    a, _b, _old, _mid = two
    new = libjxl(env.root / "新しい [1]")
    out, changed = do(env, "add", "libjxl", new, [True, "2", False])
    assert changed and read(pf)["use"]["masters"] == str(new)
    place = next(x for x in out if x.get("ask") == "setup.place")
    assert place["kind"] == "choose" and place["default"] == "0"
    assert {"key": "0", "text": "Back"} in place["options"]
    before = env.store.read("user")[0]
    out, changed = do(env, "path-on", "libjxl", new, [False, True])
    assert changed and env.store.read("user")[0] == f"{new};{before}"
    out, changed = do(env, "path-off", "libjxl", new, [True])
    assert changed and env.store.read("user")[0] == before
    assert any(str(a) in x.get("say", "") for x in out)
    out, changed = do(env, "forget", "libjxl", new, [True])
    assert changed and "masters" not in read(pf)["use"] and new.is_dir()


def test_the_system_path_is_not_offered(env, pf):  # noqa: F811
    a = libjxl(env.root / "sys")
    env.set_path(user="", system=str(a))
    before = state(env, pf)
    out, changed = do(env, "path-off", "libjxl", a, [True] * 5)
    assert not changed and state(env, pf) == before and not [x for x in out if "ask" in x]
    assert "system PATH" in out[-1]["say"]


def test_add_a_link_or_an_archive(env, pf, tmp_path):  # noqa: F811
    env.set_path(user="")
    out, changed = do(env, "add", "libjxl", "http://localhost/x.zip", [True] * 5)
    assert not changed and "only https" in out[-1]["say"]
    page = tmp_path / "page.zip"
    page.write_bytes(b"<html>")
    out, changed = do(env, "add", "libjxl", page, [True] * 5)
    assert not changed and "a web page" in out[-1]["say"] and not pf.exists()


def test_download_and_prepare_ask_first(env, pf, monkeypatch):  # noqa: F811
    env.set_path(user="")
    asked = []

    class R:
        headers = {"Content-Length": "10"}

        def close(self):
            pass
    monkeypatch.setattr(wp, "_open_https", lambda req, timeout=300, context=None:
                        (asked.append(req.full_url), R())[1])
    out, changed = do(env, "download", "magick")
    assert not changed and [x["ask"] for x in out if "ask" in x] == ["setup.download"]
    assert len(asked) == 1
    out, changed = do(env, "prepare")
    assert not changed and [x["ask"] for x in out if "ask" in x] == ["setup.prepare"]
    assert len(asked) == 1 and not pf.exists()


# --- No answer is a no ---------------------------------------------------------------------

BROKEN = {"nothing": b"", "half a line": b'{"answer": tr', "no line end": b'{"answer": true}',
          "not JSON": b"yes\n" * 9, "another kind": b'{"answer": "true"}\n' * 9,
          "a number": b'{"answer": 1}\n' * 9, "a list": b"[true]\n" * 9,
          "null": b'{"answer": null}\n' * 9, "empty lines": b"\n" * 9,
          "too deep": b"[" * 100000 + b"\n", "no text": b"\xff\xfe\n" * 9}


@pytest.mark.parametrize("answers", BROKEN)
def test_no_answer_changes_nothing(env, pf, two, answers):  # noqa: F811
    a, b, old, _mid = two
    before = state(env, pf)
    for action, name, value in (("use", "masters", old), ("path-off", "libjxl", a),
                                ("path-on", "libjxl", old), ("forget", "exiftool", b)):
        out, changed = do(env, action, name, value, BROKEN[answers])
        assert not changed and state(env, pf) == before, (action, out)
        assert [x for x in out if "ask" in x], action


def test_a_question_whose_default_is_yes_is_a_no_too():
    out = io.StringIO()
    ui = wp.JsonLinesUI(io.BytesIO(b""), out)
    assert ui.confirm("setup.undo", "?", default=True) is False
    assert ui.choose("x", "?", [("1", "a"), ("0", "Back")], default="1") == "0"
    assert ui.ask_text("x", "?", "C:\\default") == ""
    # The end was seen: nothing more is asked, nobody would answer.
    assert out.getvalue().count('"ask"') == 1


def test_a_closed_pipe_ends_the_questions():
    class Closed(io.StringIO):
        def write(self, s):
            raise BrokenPipeError()
    ui = wp.JsonLinesUI(io.BytesIO(b'{"answer": true}\n' * 5), Closed())
    ui.line("x")
    assert ui.confirm("a", "?") is False


# --- Through the real program ------------------------------------------------------------------

def _env(tmp_path, **more):
    home = tmp_path / "家 [1]"
    home.mkdir(exist_ok=True)
    store = tmp_path / "store.json"
    if not store.exists():
        store.write_text(json.dumps({"user": {"value": os.environ["PATH"], "type": 2}}),
                         encoding="utf-8")
    e = dict(os.environ, USERPROFILE=str(home), LOCALAPPDATA=str(tmp_path / "local"),
             JXLPHOTO_SETUP_PATH_STORE=str(store), PYTHONDONTWRITEBYTECODE="1", **more)
    e.pop("JXLPHOTO_PROGRAMS", None)
    e.pop("PYTHONIOENCODING", None)
    return e, home / ".jxl_photo_programs.json"


def _run(tmp_path, *argv, stdin=b""):
    e, file = _env(tmp_path)
    r = subprocess.run([sys.executable, str(Path(wp.__file__)), "setup", *map(str, argv)], env=e,
                       input=stdin, capture_output=True, timeout=120)
    return r, file


@pytest.mark.skipif(shutil.which("cjxl") is None, reason="needs libjxl")
def test_the_program_speaks_json_only(tmp_path):
    here = Path(shutil.which("cjxl")).parent
    mine = tmp_path / "版 [2] 5%"
    mine.mkdir()
    for n in ("cjxl", "djxl", "jxlinfo"):
        shutil.copy2(here / f"{n}.exe", mine)
    r, _file = _run(tmp_path, "--json")
    assert r.returncode == 0 and r.stderr == b"" and len(r.stdout.splitlines()) == 1
    r.stdout.decode("ascii")
    assert {x["place"] for x in json.loads(r.stdout)["runs"]} == {"libjxl", "exiftool", "magick"}
    yes, no = b'{"answer": true}\n', b'{"answer": false}\n'
    untested = json.loads(r.stdout)["path"]["libjxl"]["version"] != TESTED["libjxl"]
    r, file = _run(tmp_path, "--json", "--do", "add", "--program", "libjxl", "--value", mine,
                   stdin=(yes if untested else b"") + yes + b'{"answer": "1"}\n' + no)
    lines = [json.loads(x) for x in r.stdout.splitlines()]
    assert r.returncode == 0 and lines[-1] == {"done": True, "changed": True}, lines
    assert json.loads(file.read_text(encoding="utf-8"))["use"] == {"libjxl": str(mine)}
    r, file = _run(tmp_path, "--json", "--do", "forget", "--program", "libjxl", "--value", mine)
    assert json.loads(r.stdout.splitlines()[-1]) == {"done": True, "changed": False}
    assert json.loads(file.read_text(encoding="utf-8"))["use"] == {"libjxl": str(mine)}


def test_a_window_that_dies_at_a_question_changes_nothing(tmp_path):
    here = Path(shutil.which("cjxl") or "x").parent
    if not (here / "cjxl.exe").is_file():
        pytest.skip("needs libjxl")
    e, file = _env(tmp_path)
    p = subprocess.Popen([sys.executable, str(Path(wp.__file__)), "setup", "--json", "--do", "add",
                          "--program", "libjxl", "--value", str(here)], env=e,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for line in p.stdout:
            if b'"ask"' in line:
                break
        p.stdout.close()
        p.stdin.close()
        p.wait(timeout=60)
    finally:
        if p.poll() is None:
            p.kill()
        p.stderr.close()
    # Untested version: refused at that question. Else listed (no question
    # comes before it), and nothing is in use.
    assert not file.exists() or json.loads(file.read_text(encoding="utf-8"))["use"] == {}


@pytest.mark.parametrize("argv", [
    ["--do", "add"], ["--json", "--check"], ["--json", "--program", "libjxl"],
    ["--json", "--do", "fly"], ["--json", "--do", "add", "--program", "masters", "--value", "x"],
    ["--json", "--do", "use", "--program", "masters"],
    ["--json", "--do", "use", "--program", "ffmpeg", "--value", "x"],
    ["--json", "--do", "forget", "--program", "libjxl", "--value", " "]])
def test_a_wrong_command_line_does_nothing(argv, capsys):
    with pytest.raises(SystemExit) as e:
        wp._setup_main(argv)
    assert e.value.code == 2 and capsys.readouterr().out == ""


def test_an_error_is_json_too(env, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(wp, "_setup_json", lambda store: 1 / 0)
    assert wp._setup_main(["--json"]) == 1
    assert json.loads(capsys.readouterr().out)["done"] is False
