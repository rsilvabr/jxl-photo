"""Which libjxl, ExifTool and ImageMagick run (gui/programs.py): that Compare and
Convert take the same copy, that one that is gone stops both with one sentence,
and that nothing but a clear yes changes anything. With jxl-photo's real setup, a
home folder made for each test, and a PATH that only the setup sees; nothing is
downloaded (the only way out is a closed port)."""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import compare, convert, engine, parts, paths, programs, server, shell  # noqa: E402
from test_gui_deeper import picture, write  # noqa: E402
from test_gui_server import ask, wait_done  # noqa: E402

needs = pytest.mark.skipif(os.name != "nt" or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs the tools")
OLD = Path(os.environ.get("JXLGUI_LIBJXL_0112") or r"C:\user_tools\libjxl\0.11.2")
needs_old = pytest.mark.skipif(not (OLD / "cjxl.exe").is_file(), reason="LOUD: no libjxl 0.11.2 here (JXLGUI_LIBJXL_0112)")
pytestmark = needs


def until(f, wait=60):
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if x := f():
            return x
        time.sleep(0.02)
    raise AssertionError("it did not come")


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A user folder of its own: his choice, his PATH."""
    h = tmp_path / "home"
    h.mkdir()
    monkeypatch.setenv("USERPROFILE", str(h))
    monkeypatch.delenv(programs.ENV, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    store = tmp_path / "path.json"
    dirs = dict.fromkeys(str(Path(shutil.which(n)).parent) for n in ("cjxl", "exiftool", "magick"))
    store.write_text(json.dumps({"user": {"value": ";".join(dirs), "type": 2}}), "utf-8")
    monkeypatch.setenv("JXLPHOTO_SETUP_PATH_STORE", str(store))
    for n in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY"):          # no way out of this computer
        monkeypatch.setenv(n, "http://127.0.0.1:9")
    monkeypatch.setattr(programs, "_known", programs._Known())
    monkeypatch.setattr(programs, "_talk", None)
    return h


@pytest.fixture
def app(tmp_path, monkeypatch, home):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    a = server.App(shell.NoShell())
    s, _ = server.serve(a)
    a.port = s.server_address[1]
    a.said, tell = [], a.notify
    a.notify = lambda ev: (a.said.append(ev), tell(ev))
    monkeypatch.setattr(programs, "tell", a.notify)
    assert a.about_known.wait(90)
    yield a
    s.shutdown()
    a.close()


def chosen(home, masters=None, rest=None, **use):
    """The file of the choice, as the setup writes it."""
    e = lambda f, v: {"program": "libjxl", "version": v, "folder": str(f), "from": "folder", "sha256": None, "added": "2026-12-23"}
    rows, u = [], {}
    if masters:
        rows, u = rows + [e(masters, "0.11.2")], {**u, "masters": str(masters)}
    if rest:
        rows, u = rows + [e(rest, "0.13.0")], {**u, "libjxl": str(rest)}
    (home / programs.FILE).write_text(json.dumps({"schema": 1, "programs": rows, "use": {**u, **use}}), "utf-8")


def the_choice(home):
    f = home / programs.FILE
    return json.loads(f.read_text("utf-8"))["use"] if f.exists() else None


def do(app, status=200, **b):
    st, body = ask(app, "POST", "/api/programs", b)
    assert st == status, body
    return json.loads(body)


def question(app, name=None):
    q = until(lambda: programs.public()["talk"]["ask"] or programs.public()["talk"]["over"], 120)
    assert name is None or q.get("q") == name, q
    return q


def over(app):
    return until(lambda: programs.public()["talk"]["over"], 120)


@pytest.fixture
def old(tmp_path):
    """A copy of 0.11.2 that a test may take away."""
    f = tmp_path / "libjxl 0.11.2 [テスト]"
    f.mkdir()
    for n in ("cjxl.exe", "djxl.exe", "jxlinfo.exe"):
        shutil.copy2(OLD / n, f)
    return f


@pytest.fixture
def tiffs(tmp_path):
    d = tmp_path / "Kyoto [final]"
    d.mkdir()
    for n in range(4):
        write(d / f"{n}.tif", picture(n, w=420, h=300))
    return d


# --- nothing chosen ------------------------------------------------------------------------------------

def test_without_a_choice_no_program_is_asked(home, monkeypatch):
    monkeypatch.setattr(programs, "_answer", lambda: pytest.fail("asked"))
    assert programs.path_of("cjxl") is None and programs.path_of("cjxl", True) is None and programs.path_of("butteraugli_main") is None
    programs.ready()
    assert not programs.fine() and paths.tool("cjxl", True) == paths.tool("cjxl")


def test_the_file_is_where_jxl_photo_looks(home, tmp_path, monkeypatch):
    """The rule is the toolkit's; both are asked, for each of its places."""
    sys.path.insert(0, str(ROOT))
    import jxl_photo_common as common
    monkeypatch.setattr(paths, "SCRIPTS_DIR", tmp_path / "scripts")
    (tmp_path / "scripts").mkdir()
    same = lambda: programs.place_of_choice() == common._programs_file(tmp_path / "scripts")
    assert same() and programs.place_of_choice() == home / programs.FILE
    (tmp_path / "scripts" / programs.FILE).write_text("{}")
    assert same() and programs.place_of_choice().parent == tmp_path / "scripts"
    for v in ("", " ", '"C:\\x\\y.json"', "relative.json"):
        monkeypatch.setenv(programs.ENV, v)
        assert same()
    assert (programs.FILE, programs.ENV) == (common._PROGRAMS_FILE, common._PROGRAMS_ENV) and programs.NAMES == common._PROGRAM_NAMES


def test_what_the_page_is_told(app):
    r = do(app, do="look")
    v = r["view"]
    assert v["all"] and not v["any"] and not v["missing"] and v["version"] == paths.version() and v["can"]
    assert [(x["place"], x["same"], x["from"]) for x in v["rows"]] == [("masters", True, "path"), ("libjxl", False, "path"), ("exiftool", False, "path"), ("magick", False, "path")]
    assert v["thumbs"] is None and r["sync"] == "" and r["gone"] is None and not r["fine"]


# --- a version is added, and chosen ------------------------------------------------------------------------

@needs_old
def test_0112_is_added_for_masters_and_taken_by_both(app, home, old, monkeypatch):
    """The questions of the real setup, one by one; then who runs what."""
    monkeypatch.setattr(app.shell, "pick_folder", lambda t: str(old))
    asked = []
    do(app, do="add", program="libjxl", how="folder")
    while "q" in (q := question(app)):
        asked.append((q["q"], q["action"]))
        assert the_choice(home) in (None, {}) or q["q"] == "setup.path"
        do(app, do="answer", n=q["n"], answer=True)
        until(lambda: (programs.public()["talk"]["ask"] or {}).get("n") != q["n"])
    assert [a for a, _ in asked] == ["setup.confirm", "setup.use"]                # and never one about the PATH
    assert q["changed"] and the_choice(home) == {"masters": str(old)}
    assert Path(paths.tool("cjxl", True)).parent == old and Path(paths.tool("cjxl")).parent != old and Path(paths.tool("djxl")).parent != old
    assert programs.fine()
    v = do(app, do="look")["view"]
    assert v["any"] and v["list"][0]["masters_only"] and v["list"][0]["in_use"] == ["masters"] and v["rows"][0]["from"] == "chosen"
    # ... and back; the version stays on the list
    do(app, do="usual")
    assert over(app)["changed"] and the_choice(home) == {} and paths.tool("cjxl", True) == paths.tool("cjxl") and not programs.fine()
    # by its id, and only for what fits it
    e = do(app, do="look")["view"]["list"][0]["id"]
    do(app, do="use", place="libjxl", id=e)
    o = over(app)
    assert not o["changed"] and "masters only" in o["why"] and the_choice(home) == {}
    assert json.loads(ask(app, "POST", "/api/programs", {"do": "use", "place": "masters", "id": str(old)})[1])["error"] == "prog.late"      # a folder is no id
    do(app, do="forget", id=e)
    assert over(app)["changed"] and not do(app, do="look")["view"]["list"] and (old / "cjxl.exe").is_file()


@needs_old
@pytest.mark.parametrize("what", ["forget", "forget and no", "two steps", "listed"])
def test_done_is_said_only_of_what_was_done(app, home, old, monkeypatch, what):
    """The file changed: the menu wrote it, not this window. Seen by the check as "Done"."""
    chosen(home, masters=old)
    if what == "listed":
        (home / programs.FILE).unlink()
        monkeypatch.setattr(app.shell, "pick_folder", lambda t: str(old))
        do(app, do="add", program="libjxl", how="folder")
        do(app, do="answer", n=question(app, "setup.confirm")["n"], answer=True)
        q = until(lambda: (x := programs.public()["talk"]["ask"]) and x["q"] == "setup.use" and x, 120)
        do(app, do="answer", n=q["n"], answer=False)
        assert over(app)["word"] == "listed" and the_choice(home) == {}
        return
    e = do(app, do="look")["view"]["list"][0]["id"]
    if what.startswith("forget"):
        do(app, do="forget", id=e)
        q = question(app, "setup.confirm")
        f = home / programs.FILE
        f.write_text(f.read_text("utf-8") + " \n", "utf-8")                       # another setup writes meanwhile
        do(app, do="answer", n=q["n"], answer=what == "forget")
        o = over(app)
        assert o["word"] == ("not_done" if what == "forget" else "same") and not o["changed"] and bool(o["why"]) == (what == "forget")
        assert what != "forget" or "changed meanwhile" in o["why"]
        assert the_choice(home) == {"masters": str(old)}
        return
    chosen(home, masters=old, rest=Path(paths.tool("djxl")).parent)
    programs.now()
    real, n = programs.Talk._one, []

    def one(self, *step):                                                          # the second of two can't write
        n.append(step)
        return real(self, *step) if len(n) == 1 else {"done": False, "error": "another setup is writing it"}
    monkeypatch.setattr(programs.Talk, "_one", one)
    do(app, do="usual")
    o = over(app)
    assert o["word"] == "not_all" and o["why"] == "another setup is writing it" and "masters" not in the_choice(home) and "libjxl" in the_choice(home)


@needs_old
@pytest.mark.parametrize("how", ["no", "nothing", "a word", "a number", "stop", "closed"])
def test_no_answer_is_a_no(app, home, old, monkeypatch, how):
    monkeypatch.setattr(app.shell, "pick_folder", lambda t: str(old))
    do(app, do="add", program="libjxl", how="folder")
    q = question(app, "setup.confirm")
    if how == "stop":
        do(app, do="stop")
    elif how == "closed":                                   # the window goes away
        programs.close()
    else:
        do(app, do="answer", n=q["n"], **({} if how == "nothing" else {"answer": {"no": False, "a word": "true", "a number": 1}[how]}))
    o = over(app)
    assert not o["changed"] and the_choice(home) in (None, {}) and paths.tool("cjxl", True) == paths.tool("cjxl")
    assert not (home / programs.FILE).exists()


def test_an_answer_counts_for_its_own_question_only(app, home, monkeypatch, tmp_path):
    monkeypatch.setattr(app.shell, "pick_files", lambda t, k: [str(unknown_archive(tmp_path))])
    do(app, do="add", program="exiftool", how="file")
    q = question(app, "setup.unknown_archive")
    for n in (q["n"] + 1, q["n"] - 1, None, "1"):
        do(app, 409, do="answer", n=n, answer=True)
    assert programs.public()["talk"]["ask"]["n"] == q["n"]
    do(app, 409, do="usual")                                # one change at a time
    do(app, do="answer", n=q["n"], answer=False)
    assert not over(app)["changed"]


def unknown_archive(folder):
    """A zip that calls itself ExifTool 12.99; what is in it must never run."""
    f = folder / "x.zip"
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("exiftool-12.99/exiftool(-k).exe", b"MZ no program")
        z.writestr("exiftool-12.99/exiftool_files/perl.exe", b"MZ")
        z.writestr("exiftool-12.99/exiftool_files/lib/Image/ExifTool.pm", b"$VERSION = '12.99';\n")
    return f


def test_an_unknown_archive_says_its_name_and_waits(app, home, tmp_path, monkeypatch):
    f = unknown_archive(tmp_path)
    monkeypatch.setattr(app.shell, "pick_files", lambda t, k: [str(f)] if k == "archive" else [])
    do(app, do="add", program="exiftool", how="file")
    question(app, "setup.unknown_archive")
    k = programs.public()["talk"]
    assert k["calls"] == "ExifTool 12.99"
    do(app, do="answer", n=k["ask"]["n"], answer=False)
    assert not over(app)["changed"] and f.is_file() and not list((tmp_path / "local").rglob("*.exe"))


@pytest.mark.parametrize("link", ["http://a.example/x.zip", "file:///C:/x.zip", "C:\\tools\\x.zip", "", "https://a b/x.zip", 'https://x"y/z.zip', None, 7])
def test_only_a_secure_link_is_passed_on(app, link):
    assert do(app, 400, do="add", program="libjxl", how="link", link=link)["error"] == "prog.link"
    assert programs._talk is None


def test_a_failed_download_offers_other_ways(app, home, tmp_path, monkeypatch):
    """What is missing, no network, then a folder of this computer: with the real setup."""
    tools = Path(shutil.which("exiftool")).parent
    store = tmp_path / "path.json"
    rest = [d for d in json.loads(store.read_text())["user"]["value"].split(";") if Path(d) != tools]
    store.write_text(json.dumps({"user": {"value": ";".join(rest), "type": 2}}), "utf-8")
    v = do(app, do="look")["view"]
    assert [m["program"] for m in v["missing"]] == ["exiftool"] and v["missing"][0]["size"] > 1e6 and not v["all"]
    do(app, do="prepare")
    do(app, do="answer", n=question(app, "setup.prepare")["n"], answer=True)
    q = until(lambda: (x := programs.public()["talk"]["ask"]) and x["q"] == "setup.failed" and x, 120)
    assert q["kind"] == "choose" and [o["key"] for o in q["options"]] == ["t", "a", "0"]
    monkeypatch.setattr(app.shell, "pick_folder", lambda t: "")
    assert do(app, do="answer", n=q["n"], how="folder")["cancelled"] and programs.public()["talk"]["ask"]["n"] == q["n"]      # still asked
    monkeypatch.setattr(app.shell, "pick_folder", lambda t: str(tmp_path / "home"))
    do(app, do="answer", n=q["n"], how="folder")                                  # nothing in there: asked where it is
    q = until(lambda: (x := programs.public()["talk"]["ask"]) and x["q"] == "setup.folder" and x, 120)
    monkeypatch.setattr(app.shell, "pick_folder", lambda t: str(tools))
    do(app, do="answer", n=q["n"], how="folder")
    q = until(lambda: (x := programs.public()["talk"]["ask"]) and x["q"] == "setup.use" and x, 120)
    do(app, do="answer", n=q["n"], answer=True)
    assert over(app)["changed"] and the_choice(home) == {"exiftool": str(tools)}
    assert do(app, do="look")["view"]["all"]


def test_every_question_of_the_setup_has_its_words():
    """A new one in jxl-photo is seen here, before a user meets it."""
    text = (ROOT / engine.toolkit.WIZARD).read_text("utf-8")
    names = set(re.findall(r'"(setup\.[a-z_]+)"', text))
    words, js = parts.words(), (paths.WEB_DIR / "programs.js").read_text("utf-8")
    listed = set(re.findall(r'"([a-z_]+)"', re.search(r'return \[([^\]]+)\]\.includes\(s\)', js)[1])) | {"use", "confirm"}
    assert {n.removeprefix("setup.") for n in names - set(programs.NEVER)} == listed and set(programs.NEVER) <= names
    asked = (listed - {"confirm"}) | {"forget", "untested", "use_masters", "other"}
    assert all(f"ask.{w}" in words for w in asked)
    assert "is not the version" in text and re.search(r'for masters\?"', text)      # by these the page tells two questions of one name apart


# --- the same copy in Compare and in Convert ------------------------------------------------------------------

def opened(app, folder, only=None):
    app.open_paths([str(only or folder)])
    wait_done(app.col)
    return app.col.items


def post(app, path, status=200, **b):
    st, body = ask(app, "POST", "/api/" + path, b)
    assert st == status, body
    return json.loads(body)


@needs_old
@pytest.mark.parametrize("d", [0.01, 0.05])
def test_compare_shows_the_file_convert_writes(app, home, tiffs, d, tmp_path):
    """The same bytes, by libjxl 0.11.2 for masters, and others than 0.13 makes."""
    chosen(home, masters=OLD)
    it = opened(app, tiffs, tiffs / "0.tif")[0]
    p = post(app, "open", id=it.id)
    post(app, "want", id=it.id, d=d, e=7, view=[0, 0, 400, 300, 0])
    r = until(lambda: (x := app.compare.photos[p["id"]].results.get((d, 7))) and x.size and x, 120)
    app.outs["masters"] = str(tmp_path / "out")
    post(app, "run", task="masters", kinds=["tiff"], opts={"d": d, "e": 7})
    app.run.wait(120)
    made = tmp_path / "out" / "0.jxl"
    assert app.run.ok and pixels(made) == pixels(r.file)
    said = lambda exe: subprocess.run([exe, str(made), "-v"], capture_output=True, text=True).stdout
    assert said(str(OLD / "jxlinfo.exe"))
    chosen(home)                                                                  # and as it comes
    app.outs["masters"] = str(tmp_path / "out2")
    post(app, "run", task="masters", kinds=["tiff"], opts={"d": d, "e": 7})
    app.run.wait(120)
    assert pixels(tmp_path / "out2" / "0.jxl") != pixels(made)
    assert app.run.plan.opts["d"] == 0.05                                          # 0.01 is no distance there: the nearest, never 0


def pixels(f):
    """The picture data of a JXL, without the notes around it (they hold the time)."""
    b, at, out = Path(f).read_bytes(), 0, b""
    if b[:2] == b"\xff\x0a":
        return b
    while at < len(b):
        n = int.from_bytes(b[at:at + 4], "big")
        name, head = b[at + 4:at + 8], 8
        if n == 1:
            n, head = int.from_bytes(b[at + 8:at + 16], "big"), 16
        n = n or len(b) - at
        if name in (b"jxlc", b"jxlp"):
            out += b[at + head:at + n]
        at += n
    assert out
    return out


@needs_old
def test_the_part_in_view_and_the_sum_take_it_too(app, home, tiffs):
    chosen(home, masters=OLD)
    assert engine.cjxl_crop_cmd(0.1, 7, masters=True)[0] == str(OLD / "cjxl.exe") and engine.cjxl_crop_cmd(0.1, 7)[0] == paths.tool("cjxl")
    cmds, run = [], engine.run_bytes
    items = opened(app, tiffs)
    try:
        engine.run_bytes = lambda cmd, *a, **k: (cmds.append(cmd[0]), run(cmd, *a, **k))[1]
        app.estimator.estimate(items[:1], 0.1, 7)
        app.estimator.estimate(items[:1], 0.1, 7, copies=True)
        p = compare.Photo(items[0])
        p.read()
        app.compare.encode_piece(p, (0, 0, 128, 128), 0.1, 7, [None])
    finally:
        engine.run_bytes = run
    assert cmds == [str(OLD / "cjxl.exe"), paths.tool("cjxl"), str(OLD / "cjxl.exe")]


@needs_old
def test_another_choice_makes_everything_open_anew(app, home, tiffs):
    """Changed by the menu or another window: Compare keeps nothing of the copy before."""
    it = opened(app, tiffs, tiffs / "0.tif")[0]
    post(app, "open", id=it.id)
    post(app, "want", id=it.id, d=1, e=7)
    until(lambda: app.compare.photos[it.id].results[(1.0, 7)].size, 120)
    asker = engine.probe.child
    chosen(home, masters=OLD)
    assert post(app, "want", 409, id=it.id, d=1, e=7)["error"] == "prog.moved"
    assert it.id not in app.compare.photos and not app.compare.idle and engine.probe.child is not asker
    assert [e for e in app.said if e.get("moved")]
    post(app, "open", id=it.id)
    assert not app.compare.photos[it.id].results
    post(app, "want", id=it.id, d=1, e=7)                                         # once, not again and again


# --- a chosen copy that is gone ----------------------------------------------------------------------------------

@needs_old
def test_a_copy_that_is_gone_stops_both_before_anything(app, home, tiffs, old, tmp_path):
    chosen(home, masters=old)
    it = opened(app, tiffs)[0]
    away = old.with_name("away")
    old.rename(away)
    out = tmp_path / "out"
    app.outs["masters"] = str(out)
    assert post(app, "open", 409, id=it.id)["error"] == "prog.stopped"
    assert post(app, "run", 409, task="masters", kinds=["tiff"])["error"] == "prog.stopped"
    assert app.run is None and not out.exists()
    g = programs.public()["gone"]
    assert g["place"] == "masters" and g["name"] == "libjxl 0.11.2" and g["why"]
    with pytest.raises(programs.Gone):
        paths.tool("cjxl", True)
    assert paths.tool("cjxl")                                                     # (a picture of another kind can still be shown)
    assert it.thumb() and it.ok
    away.rename(old)                                                              # the drive is back
    programs.ready()
    post(app, "open", id=it.id)
    assert programs.public()["gone"] is None


@needs_old
def test_what_failed_meanwhile_is_asked_again(app, home, tiffs, old, tmp_path):
    """Which JXLs become one TIFF: not known while a program is gone, and known again when it is back."""
    f = tmp_path / "x.jxl"
    subprocess.run([paths.tool("cjxl"), "-", str(f), "-d", "1", "--quiet"], input=b"P6\n64 64\n255\n" + bytes(64 * 64 * 3), check=True)
    new = tmp_path / "new"
    shutil.copytree(Path(paths.tool("cjxl")).parent, new, ignore=lambda d, n: [x for x in n if x not in ("cjxl.exe", "djxl.exe", "jxlinfo.exe")])
    chosen(home, rest=new)
    opened(app, tmp_path, f)
    away = tmp_path / "away"
    engine.probe.rest()
    new.rename(away)
    post(app, "plan", task="tiff", kinds=["jxl"])
    until(lambda: app.col.tiffs_error)
    assert post(app, "plan", 400, task="tiff", kinds=["jxl"])["error"] == "err.marks"
    away.rename(new)
    post(app, "plan", task="tiff", kinds=["jxl"])
    until(lambda: app.col.tiffs)
    assert post(app, "plan", task="tiff", kinds=["jxl"])["todo"] == 1


@needs_old
def test_jpegs_xl_are_not_called_damaged_for_it(app, home, tiffs, old, tmp_path):
    f = tmp_path / "x.jxl"
    subprocess.run([paths.tool("cjxl"), "-", str(f), "-d", "1", "--quiet"], input=b"P6\n64 64\n255\n" + bytes(64 * 64 * 3), check=True)
    new = tmp_path / "new"
    shutil.copytree(Path(paths.tool("cjxl")).parent, new, ignore=lambda d, n: [x for x in n if x not in ("cjxl.exe", "djxl.exe", "jxlinfo.exe")])
    chosen(home, rest=new)
    assert Path(paths.tool("djxl")).parent == new
    new.rename(tmp_path / "away")
    it = opened(app, tmp_path, f)[0]
    assert it.thumb() == b"" and not it.unread                                    # nothing is said about the photo
    (tmp_path / "away").rename(new)
    assert it.thumb()


@needs_old
@pytest.mark.parametrize("lanes", [1, 3])
def test_taken_away_between_two_photos(app, home, tiffs, old, tmp_path, monkeypatch, lanes):
    """One sentence at the end. What was not made counts as not begun, and no photo as failed."""
    chosen(home, masters=old)
    opened(app, tiffs)
    app.outs["masters"] = str(tmp_path / "out")
    real, away, first = convert.Run._one, tmp_path / "away", []

    def one(self, *a):
        first or first.append(self)                          # (only in the first run)
        real(self, *a)
        if self is first[0] and len(self.ok) >= 1 and old.exists():
            until(lambda: _moved(old, away))
    monkeypatch.setattr(convert.Run, "_one", one)
    post(app, "run", task="masters", kinds=["tiff"], opts={"d": 0.1, "e": 7, "lanes": lanes, "verify": True})
    app.run.wait(180)
    r = app.run.public()
    assert r["state"] == "done" and r["failed_n"] == 0 and 1 <= r["ok"] < 4 and r["gone"]["why"]
    assert r["not_started"] == 4 - r["ok"] and len(list((tmp_path / "out").iterdir())) == r["ok"]
    away.rename(old)
    post(app, "run", task="masters", kinds=["tiff"], opts={"d": 0.1, "e": 7})      # again: what is done is skipped
    app.run.wait(180)
    assert len(list((tmp_path / "out").glob("*.jxl"))) == 4 and not app.run.failed


def _moved(a, b):
    try:
        a.rename(b)
        return True
    except OSError:                                         # a program of it is running
        return False


@pytest.mark.parametrize("what", ["{", "[]", '{"schema": 2}', '{"schema": 1, "programs": [], "use": {"libjxl": "C:\\\\x"}}'])
def test_a_list_that_cannot_be_read_stops_too_and_is_kept(app, home, tiffs, what):
    (home / programs.FILE).write_text(what)
    it = opened(app, tiffs)[0]
    assert post(app, "open", 409, id=it.id)["error"] == "prog.stopped"
    g = do(app, do="look")["gone"]
    assert g["name"] == "" and g["why"]
    do(app, do="usual", place="")
    q = question(app, "setup.new_list")
    assert (home / programs.FILE).read_text() == what
    do(app, do="answer", n=q["n"], answer=True)
    over(app)
    assert the_choice(home) == {} and (home / (programs.FILE + ".bak")).read_text() == what
    post(app, "open", id=it.id)


def test_no_answer_of_jxl_photo_is_not_nothing_chosen(home, monkeypatch):
    chosen(home)
    monkeypatch.setattr(programs, "_answer", lambda: (_ for _ in ()).throw(ValueError("it said nothing")))
    with pytest.raises(programs.Gone):
        programs.ready()
    with pytest.raises(programs.Gone):
        paths.tool("djxl")


def test_nothing_begins_while_the_programs_are_changed(app, home, tiffs, tmp_path, monkeypatch):
    opened(app, tiffs)
    monkeypatch.setattr(app.shell, "pick_files", lambda t, k: [str(unknown_archive(tmp_path))])
    do(app, do="add", program="exiftool", how="file")
    q = question(app)
    for name, b in (("run", {"task": "masters", "kinds": ["tiff"]}), ("look", {"names": []}), ("routine", {"steps": {}})):
        assert post(app, name, 409, **b)["error"] == "prog.busy"
    do(app, do="answer", n=q["n"], answer=False)
    over(app)
    # and the other way round
    app.outs["masters"] = str(tmp_path / "out")
    monkeypatch.setattr(convert.Run, "_one", lambda self, *a: time.sleep(0.6))
    post(app, "run", task="masters", kinds=["tiff"])
    assert post(app, "programs", 400, do="usual")["error"] == "err.run_on"
    assert do(app, do="look")
    app.run.wait(60)


# --- the command, and what the settings of Sync do with it ------------------------------------------------------------

def test_the_window_asks_the_setup_for_these_things_only():
    assert engine.setup_cmd()[-2:] == ["setup", "--json"]
    assert engine.setup_cmd("add", "libjxl", "--x")[-2:] == ["libjxl", "--value=--x"]
    for bad in (("path-on", "libjxl"), ("path-off", "libjxl"), ("--apply-system-path", ""), ("use", "--tools-dir")):
        with pytest.raises(engine.Refused):
            engine.setup_cmd(*bad)


def test_what_the_folder_of_sync_makes_of_the_choice(app, home, tmp_path):
    k = tmp_path / "kit"
    k.mkdir()
    app.today.folder = str(k)
    f = k / engine.toolkit.SCRIPTS[1]
    f.write_text("x = 1")
    assert programs._sync(app) == "old"
    f.write_text(f"_PROGRAMS_FILE = '{programs.FILE}'")
    assert programs._sync(app) == ""
    (k / programs.FILE).write_text("{}")
    assert programs._sync(app) == "own"
    app.today.folder = ""


def test_the_setup_locks_where_the_menu_does(monkeypatch, tmp_path):
    monkeypatch.setenv("TEMP", "C:\\t")
    monkeypatch.setenv("TMP", "C:\\t")
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    assert paths.child_env()["TEMP"] != "C:\\t" and programs.setup_env()["TEMP"] == "C:\\t" == programs.setup_env()["TMP"]


def test_the_distance_goes_below_005_only_for_a_master():
    assert [convert.clean_distance(d, True) for d in (0, 0.004, 0.01, 0.014, 0.02, 0.04, 0.05, 30)] == [0, 0, 0.01, 0.01, 0.02, 0.04, 0.05, 25]
