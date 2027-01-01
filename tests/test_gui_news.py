"""News of a version (gui/news.py), on a server made here; the program of the
user's own that is optional (gui/origin.py); one folder for his jxl-photo to work
in (gui/folders.py), against a stand-in, for its command is still to come."""
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("imagecodecs")

from _kept_bytecode import copy_scripts  # noqa: E402
from gui import calls, engine, folders, news, origin, paths, server, shell, toolkit  # noqa: E402

NOW, BEGIN = 1_800_000_000, news.begin


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    monkeypatch.delenv("JXLPHOTO_NO_UPDATE_CHECK", raising=False)
    monkeypatch.setattr(news, "begin", lambda app: None)
    monkeypatch.setattr(news, "_browser", lambda url: pytest.fail("a browser"))
    a = server.App(shell.NoShell())
    a.said = []
    a.notify = a.said.append
    yield a
    a.close()


@pytest.fixture
def github(monkeypatch):
    """A made server: what it answers, and every question it got."""
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            g.asked.append((self.path, dict(self.headers)))
            code, body = g.answer
            self.send_response(code)
            if code == 302:
                self.send_header("Location", g.url)
            self.end_headers()
            self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    class g:
        asked, answer, url = [], (200, []), f"http://127.0.0.1:{s.server_address[1]}/releases"
    monkeypatch.setenv("JXLGUI_NEWS_URL", g.url)
    yield g
    s.shutdown()
    s.server_close()


def rel(tag, **k):
    return {"tag_name": tag, "draft": False, "prerelease": "-" in tag, "html_url": "https://evil.example/x", **k}


# --- who hears of what ---------------------------------------------------------------------------------

@pytest.mark.parametrize("mine,others,heard", [
    ("3.0.0-beta1", ["3.0.0-beta1"], ""), ("3.0.0-beta1", ["3.0.0-beta2"], "3.0.0-beta2"), ("3.0.0-beta2", ["3.0.0-beta1"], ""),
    ("3.0.0-beta9", ["3.0.0-beta10"], "3.0.0-beta10"), ("3.0.0-beta2", ["3.0.0-rc1"], "3.0.0-rc1"), ("3.0.0-rc1", ["3.0.0"], "3.0.0"),
    ("3.0.0-beta1", ["3.0.0", "3.0.0-beta3"], "3.0.0"), ("3.0.0-beta1", ["3.0.0", "3.1.0-beta1"], "3.1.0-beta1"),
    ("3.0.0", ["3.1.0-beta1"], ""), ("3.0.0", ["3.0.1", "3.1.0-rc3"], "3.0.1"), ("3.0.0", ["3.0.0"], ""), ("3.0.1", ["3.0.0"], ""),
    ("3.0.0", ["", "3.0.1"], ""), ("3.0.0", ["3.0.1", "3.0.2"], "3.0.1"), ("3.0.0-beta1", ["", "3.0.1"], "3.0.1"),      # GitHub says that it is a test, its name does not
    ("3.0.0", ["", "3.0.0-beta2"], ""), ("2.31.3-dev6", ["2.31.4"], ""), ("2.31.3-dev6", ["", "3.0.0-beta1"], "3.0.0-beta1"),
    ("", ["3.0.0"], ""), ("3.0.0", ["x", None], ""), ("3.0.0", [None, 7], ""), ("3.0.0", ["3.0.1-dev2", "3.0.1-dev2"], "")])
def test_who_hears_of_what(mine, others, heard):
    assert news.newer(mine, *others) == heard


def test_what_is_read_of_the_list():
    r = news.read([rel("v3.0.0"), rel("v3.0.1", draft=True), rel("v3.0.2", prerelease=True), rel("v3.1.0-beta2"), rel("v3.1.0-beta10"), rel("v2.31.4"),
                   rel("v3.0.0-exe1"), rel("3.0.9"), rel("v4.0.0/../../x"), rel("v9.9.9\n"), rel("v９.9.9"), rel("v99999.0.0"), rel("v5.0.0 <b>"), {"tag_name": ["v6.0.0"]}, {}, "v7.0.0", None])
    assert r == {"final": "3.0.0", "test": "3.1.0-beta10"}
    with pytest.raises(ValueError):
        news.read({"message": "rate limit"})


# --- asking ----------------------------------------------------------------------------------------------

def test_once_a_week_and_with_nothing_of_the_user(app, github, monkeypatch):
    monkeypatch.setattr(paths, "version", lambda: "3.0.0-beta1")
    github.answer = 200, [rel("v3.0.0-beta2"), rel("v2.31.4")]
    assert news.check(app, NOW)
    assert app.said[-1]["t"] == "news" and app.said[-1]["new"] == "3.0.0-beta2"
    path, sent = github.asked[0]
    assert path == "/releases" and sent["User-Agent"] == "jxl-photo-update-check"
    assert set(sent) == {"Accept", "Accept-Encoding", "Host", "User-Agent", "Connection"}
    text = json.dumps(sent) + path
    assert os.environ.get("USERNAME", "-") not in text and "beta1" not in text
    for later in (1, 86400 + 1, 6 * 86400, 7 * 86400 - 1):
        assert not news.check(app, NOW + later)
    assert len(github.asked) == 1 and news.check(app, NOW + 7 * 86400) and len(github.asked) == 2
    assert news.check(app, NOW - 5 * news.WEEK)                                   # the clock was set back: not silent for years
    assert app.call("news", {})["new"] == "3.0.0-beta2"                           # the week between, from the note


@pytest.mark.parametrize("answer", [(404, b"{}"), (403, {"message": "rate limit"}), (500, b""), (200, b"<html>"), (200, b"\xff\xfe"), (200, {"a": 1}),
                                    (200, b"[" * 100000), (302, b"")])
def test_silent_when_there_is_no_answer(app, github, answer):
    github.answer = answer
    assert not news.check(app, NOW) and not app.said and news.public(app)["new"] == ""
    assert len(github.asked) == 1                                                 # and not sent on to another address
    for hour in range(1, 28 * 24):                                                # as an open window does, for four weeks
        news.check(app, NOW + hour * 3600)
    assert len(github.asked) == 4                                                 # once a week, whatever came back
    github.answer = 200, []
    assert news.check(app, NOW + 28 * 86400)


def test_silent_without_a_network_and_with_too_much(app, github, monkeypatch):
    monkeypatch.setenv("JXLGUI_NEWS_URL", "http://127.0.0.1:9/")
    assert not news.check(app, NOW)
    monkeypatch.setenv("JXLGUI_NEWS_URL", github.url)
    for later, asked in ((3600, 0), (86400 - 1, 0), (86400, 1), (2 * 86400, 1), (8 * 86400 - 1, 1), (8 * 86400, 2)):
        news.check(app, NOW + later)                                              # nothing had left: the next day, and then once a week
        assert len(github.asked) == asked, later
    monkeypatch.setattr(news, "MOST", 1000)
    github.answer = 200, [rel("v3.0.0", body="x" * 5000)]
    told = lambda: [e for e in app.said if e["t"] != "about"]                    # (which programs are here: the window's own start)
    n = len(told())
    assert not news.check(app, NOW + 30 * 86400) and len(told()) == n


@pytest.mark.parametrize("e,left", [
    (urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed")), True), (urllib.error.URLError(ConnectionRefusedError(10061, "refused")), True),
    (urllib.error.URLError(OSError(10051, "unreachable")), True), (urllib.error.URLError(TimeoutError("timed out")), False),
    (urllib.error.URLError(ConnectionResetError(10054, "reset")), False), (urllib.error.URLError("unknown"), False),
    (urllib.error.HTTPError("u", 301, "Moved", {}, None), False), (TimeoutError(), False), (ValueError("rubbish"), False)])
def test_what_surely_never_left_this_computer(e, left):
    assert news._nothing_left(e) is left


def test_a_server_that_drips_holds_nothing_up(app, monkeypatch):
    """Its header a letter at a time: over after LONGEST, and it counts for the week."""
    s = socket.create_server(("127.0.0.1", 0))
    asked, over = [], threading.Event()

    def serve():
        while not over.is_set():
            try:
                c, _ = s.accept()
            except OSError:
                return
            asked.append(1)
            threading.Thread(target=drip, args=(c,), daemon=True).start()

    def drip(c):
        try:
            for x in b"HTTP/1.1 200 OK\r\nX-Slow: " + b"y" * 10000:
                c.send(bytes([x]))
                if over.wait(0.1):
                    break
        except OSError:
            pass
        c.close()
    threading.Thread(target=serve, daemon=True).start()
    monkeypatch.setenv("JXLGUI_NEWS_URL", f"http://127.0.0.1:{s.getsockname()[1]}/")
    monkeypatch.setattr(news, "LONGEST", 1)
    t = time.monotonic()
    assert not news.check(app, NOW) and time.monotonic() - t < 5
    assert not news.check(app, NOW + 2 * 86400) and len(asked) == 1
    over.set()
    s.close()


def test_two_windows_ask_once(app, github):
    got = []
    ts = [threading.Thread(target=lambda: got.append(news.check(app, NOW))) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert got.count(True) == 1 == len(github.asked)


def test_never_beside_a_run_and_never_when_off(app, github, monkeypatch, tmp_path):
    class Busy:
        busy = True
    app.run = Busy()
    assert not news.check(app, NOW)
    app.run = None
    app.call("news", {"do": "off"})
    assert news.off(app) == "switch" and not news.check(app, NOW)
    app.call("news", {"do": "on"})
    monkeypatch.setenv("JXLPHOTO_NO_UPDATE_CHECK", "1")
    assert news.off(app) == "computer" and not news.check(app, NOW)
    monkeypatch.delenv("JXLPHOTO_NO_UPDATE_CHECK")
    (tmp_path / "home").mkdir()
    menu = tmp_path / "home" / toolkit.CONFIG
    menu.write_text('{"check_for_updates": false}')
    assert news.off(app) == "menu" and not news.check(app, NOW)
    menu.write_text('{"check_for_updates": true}')
    assert news.off(app) == "" and not github.asked and news.check(app, NOW)


def test_the_switch_is_on_at_first_and_kept(app):
    assert app.settings["news"] is True
    app.call("news", {"do": "off"})
    assert app._load_settings()["news"] is False


def test_later_and_the_page_it_opens(app, github, monkeypatch):
    opened = []
    monkeypatch.setattr(news, "_browser", opened.append)
    monkeypatch.setattr(paths, "version", lambda: "3.0.0-beta1")
    with pytest.raises(calls.Problem):
        app.call("news", {"do": "open"})
    github.answer = 200, [rel("v3.0.0-beta2")]
    news.check(app, NOW)
    app.call("news", {"do": "open", "url": "https://evil.example"})
    assert opened == [f"https://github.com/{news._account()}/jxl-photo/releases/tag/v3.0.0-beta2"] and news._account()
    assert app.call("news", {"do": "later"}) == {"off": "", "new": "3.0.0-beta2", "later": True}
    github.answer = 200, [rel("v3.0.0")]                                          # the next one is told again
    news.check(app, NOW + news.WEEK)
    assert news.public(app) == {"off": "", "new": "3.0.0", "later": False}
    monkeypatch.setattr(paths, "version", lambda: "3.0.0")                        # updated: nothing to tell
    assert news.public(app)["new"] == ""


def test_a_note_that_was_tampered_with_opens_nothing(app, monkeypatch):
    monkeypatch.setattr(paths, "version", lambda: "3.0.0-beta1")
    news.file().parent.mkdir(parents=True, exist_ok=True)
    news.file().write_text(json.dumps({"asked": "x", "tried": True, "final": "9.0.0/../../evil", "test": ["3.0.0"]}))
    assert news.public(app)["new"] == "" and news._claim(NOW)[0]


def test_by_itself_some_seconds_after_the_start_and_after_a_run(app, github, monkeypatch):
    assert (news.START, news.WEEK) == (20, 7 * 24 * 3600)

    class Busy:
        busy = True
    app.run, slept = Busy(), []

    class Clock:                                                                  # no real waiting; it says when the window is closed
        def wait(self, s):
            slept.append(s)
            if s == 5:
                assert not github.asked
                app.run = None
            return s == 3600

        def set(self):
            pass
    app.over = Clock()
    BEGIN(app)
    end = time.time() + 20
    while 3600 not in slept and time.time() < end:
        time.sleep(0.02)
    assert slept == [20, 5, 3600] and len(github.asked) == 1


# --- photo-origin-tag -----------------------------------------------------------------------------------------

MADE = '"""made"""\nVERSION = "%s"\nimport sys\nif sys.argv[1:] == ["--version"]:\n    print("photo-origin-tag " + VERSION)\nelse:\n    open(__file__ + ".ran", "w").close()\n'


def tag(folder, version="0.9.0", name=origin.NAME, text=MADE):
    folder.mkdir(exist_ok=True)
    f = folder / name
    f.write_text(text % version if "%s" in text else text)
    return f


@pytest.fixture
def pick(app, monkeypatch):
    def go(f, status=None):
        monkeypatch.setattr(app.shell, "pick_files", lambda t, kind: [str(f)] if f and kind == "origin" else [])
        try:
            return app.call("origin", {"do": "pick"})
        except calls.Problem as e:
            return e.key
    return go


def test_the_file_is_chosen_and_remembered_with_its_sum(app, pick, tmp_path):
    f = tag(tmp_path / "Meus programas 写真")
    assert app.call("origin", {}) == {"path": ""} and pick(None) == {"cancelled": True}
    r = pick(f)
    assert r["ready"] and r["version"] == "0.9.0" and r["path"] == str(f)
    kept = app._load_settings()["origin"]
    assert kept == {"path": str(f), "sha": hashlib.sha256(f.read_bytes()).hexdigest(), "version": "0.9.0"}
    f.write_text(MADE % "0.9.1")                                                  # changed: asked again, never run meanwhile
    r = app.call("origin", {})
    assert not r["ready"] and r["why"] == "tag.changed"
    assert origin._says(app.settings["origin"]) == ""
    with pytest.raises(calls.Problem):
        app.call("origin", {"do": "allow", "sha": kept["sha"]})                   # not the bytes that are there
    assert app.call("origin", {"do": "allow", "sha": r["sha"]})["version"] == "0.9.1"
    f.unlink()
    assert app.call("origin", {})["why"] == "tag.gone"
    assert app.call("origin", {"do": "forget"}) == {"path": ""} and app._load_settings()["origin"] is None


@pytest.mark.parametrize("make,why", [
    (lambda d: tag(d, name="photo_origin_tag2.py"), "tag.name"), (lambda d: tag(d, name="Photo_Origin_Tag.py"), "tag.name"), (lambda d: d / origin.NAME, "tag.gone"),
    (lambda d: tag(d, "0.8.9"), "tag.old"), (lambda d: tag(d, text="print(1)\n"), "tag.not_one"), (lambda d: tag(d, text='VERSION = "0.9.0"\n' + "#" * (1 << 20)), "tag.big"),
    (lambda d: tag(d, text='VERSION = "0.9.0"\nraise SystemExit(3)\n'), "tag.silent"), (lambda d: tag(d, text='VERSION = "0.9.0"\nprint("9")\n'), "tag.silent")])
def test_a_file_that_does_not_serve(app, pick, tmp_path, make, why):
    assert pick(make(tmp_path / "x")) == why
    assert app._load_settings()["origin"] is None
    good = tag(tmp_path / "good")
    pick(good)
    assert pick(make(tmp_path / "x")) == why and app._load_settings()["origin"]["path"] == str(good)      # what was allowed stays


def test_a_link_does_not_serve(app, pick, tmp_path):
    f = tag(tmp_path / "x")
    (tmp_path / "y").mkdir()
    try:
        os.symlink(f, tmp_path / "y" / origin.NAME)
    except OSError:
        pytest.skip("this account makes no links")
    assert pick(tmp_path / "y" / origin.NAME) == "tag.link"


def test_the_door_lets_nothing_else_through(app, pick, tmp_path):
    f = tag(tmp_path / "x")
    pick(f)
    sha = app.settings["origin"]["sha"]
    run = lambda *a: engine.subprocess.run(paths.child_command("first") + list(a), capture_output=True, text=True, env=paths.child_env())
    assert run("--origin", str(f), sha, "--version").stdout.strip() == "photo-origin-tag 0.9.0"
    other = tag(tmp_path / "other")
    assert other.read_bytes() == f.read_bytes()
    for a in ((str(other), sha, "--version"), (str(f), "0" * 64, "--version"), (str(f), sha), ()):
        r = run("--origin", *a)
        assert r.returncode == 2 and "not started" in r.stderr
    assert not list(tmp_path.rglob("*.ran"))


REAL = Path(os.environ.get("JXLGUI_ORIGIN_TAG") or ROOT.parent / "photo-origin-tag" / origin.NAME)


@pytest.mark.skipif(not REAL.is_file(), reason="photo-origin-tag is not beside this repository")
def test_the_real_one_answers(app, pick, tmp_path):
    (tmp_path / "real").mkdir()
    r = pick(shutil.copy(REAL, tmp_path / "real"))
    assert r["ready"] and tuple(map(int, r["version"].split("."))) >= origin.LEAST


# --- one folder for his jxl-photo -------------------------------------------------------------------------------------

STAND_IN = '''import json, os, sys
TOOLKIT_VERSION = "9.9.9"
a = sys.argv[1:]
here = os.path.dirname(os.path.abspath(__file__))
if a == ["preset", "--json"]:
    print(json.dumps({"schema": 1, "do": ["save", "forget", "folders"]}))
elif a[:4] == ["preset", "--json", "--do", "folders"]:
    v = a[4][len("--value="):]
    if "bad" in v:
        print(json.dumps({"say": "one file cannot be read", "kind": "warning"})); print(json.dumps({"done": False, "error": "nothing was written"})); sys.exit(1)
    for n in ("staging", "temp"):
        os.makedirs(os.path.join(v, n), exist_ok=True)
    open(os.path.join(here, "done.txt"), "w", encoding="utf-8").write(v)
    print(json.dumps({"done": True, "changed": True}))
else:
    sys.exit(2)
'''


def his(folder, first=STAND_IN):
    folder.mkdir()
    for n in toolkit.SCRIPTS:
        (folder / n).write_text('TOOLKIT_VERSION = "9.9.9"\n')
    (folder / toolkit.WIZARD).write_text(first)
    (folder / toolkit.CONFIG).write_text('{"presets": {}}')
    return folder


@pytest.fixture
def kit(app, tmp_path, monkeypatch):
    monkeypatch.delenv("JXLPHOTO_SETTINGS", raising=False)
    monkeypatch.setattr(app.today, "refresh", lambda: app.said.append("read again"))
    app.today.folder = str(his(tmp_path / "jxl-photo LOCAL 写真"))
    yield Path(app.today.folder)
    app.today.folder = ""


def test_a_jxl_photo_knows_the_command_from_3_0_0_on(app, tmp_path, monkeypatch):
    k = tmp_path / "real"
    k.mkdir()
    copy_scripts(k)
    assert folders.known(str(k)) is True and folders.known("") is False and folders.known(str(tmp_path)) is False
    monkeypatch.setattr(paths, "SCRIPTS_DIR", k)                                          # this program's own has no folders to move
    assert folders.known(str(k)) is False


def test_the_published_ones_before_it_do_not(app, tmp_path):
    k = tmp_path / "v2.31.3"
    k.mkdir()
    for n in toolkit.SCRIPTS:
        r = subprocess.run(["git", "show", f"v2.31.3:{n}"], cwd=ROOT, capture_output=True)
        if r.returncode:
            pytest.skip("no v2.31.3 in this copy")
        (k / n).write_bytes(r.stdout)
    assert folders.known(str(k)) is False


def test_both_folders_go_into_one(app, kit, tmp_path, monkeypatch):
    assert app.call("folders", {"do": "ask"}) == {"can": True}
    monkeypatch.setattr(app.shell, "pick_folder", lambda t: "")
    assert app.call("folders", {"do": "pick"}) == {"cancelled": True}
    to = tmp_path / "Trabalho 写真"
    to.mkdir()
    monkeypatch.setattr(app.shell, "pick_folder", lambda t: str(to))
    assert app.call("folders", {"do": "pick"})["at"] == str(to)
    assert (kit / "done.txt").read_text("utf-8") == str(to) and app.said[-1] == "read again"


def test_the_two_folders_are_refused(app, kit, tmp_path, monkeypatch):
    def why(folder):
        monkeypatch.setattr(app.shell, "pick_folder", lambda t: str(folder))
        with pytest.raises(calls.Problem) as e:
            app.call("folders", {"do": "pick"})
        return e.value.key, e.value.detail
    pct, bad = tmp_path / "a%b", tmp_path / "bad"
    pct.mkdir()
    bad.mkdir()
    assert why(pct)[0] == "work.percent"                                          # the window's rules for such a folder
    assert why(bad) == ("fold.failed", "nothing was written")
    monkeypatch.setattr(app.today, "folder", str(his(tmp_path / "old", 'TOOLKIT_VERSION = "9.9.9"\nraise SystemExit(2)\n')))
    assert why(bad)[0] == "fold.old"
    monkeypatch.setattr(app.today, "folder", str(kit))
    monkeypatch.setenv("JXLPHOTO_SETTINGS", "")
    assert why(bad)[0] == "fold.env"
    monkeypatch.delenv("JXLPHOTO_SETTINGS")

    class Busy:
        busy = True
    app.run = Busy()
    assert why(tmp_path)[0] == "err.run_on"
    app.run = None
    assert not (kit / "done.txt").exists()
