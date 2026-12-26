"""The press on Convert is for what the page says (gui/convert.py: sign, changed).
Every value the page holds and the server decides anew: when it is another by
then, nothing starts, and one sentence says what is other. And what a run began
with, it ends with (gui/programs.py: Hold)."""
import json
import os
import shutil
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import convert, engine, paths, programs, server, shell  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_deeper import picture, write  # noqa: E402
from test_gui_programs import OLD, app, chosen, home, needs, needs_old, old, opened, post, tiffs, until  # noqa: E402,F401
from test_gui_server import wait_done  # noqa: E402

pytestmark = needs


@pytest.fixture
def idle(monkeypatch):
    """A run that makes nothing: only whether it begins is asked."""
    monkeypatch.setattr(convert.Run, "_one", lambda self, *a: None)


def plan(app, **opts):
    return post(app, "plan", task="masters", kinds=["tiff"], opts={"d": 0.1, "e": 7, "lanes": 2, **opts})


def press(app, p, status=200, kinds=("tiff",), **opts):
    r = post(app, "run", status, task="masters", kinds=list(kinds), opts={"d": 0.1, "e": 7, "lanes": 2, **opts}, seen=p["sign"])
    if status == 200:
        app.run.wait(120)
    return r


# --- another libjxl than the page spoke of ------------------------------------------------------------------

@needs_old
def test_001_said_and_the_choice_changed_before_the_press(app, home, tiffs, tmp_path):
    """The check's own sequence: 0.01 was said, and masters without loss were made without a word."""
    chosen(home, masters=OLD)
    opened(app, tiffs)
    app.outs["masters"] = str(tmp_path / "out")
    p = plan(app, d=0.01)
    assert p["opts"]["d"] == 0.01
    chosen(home)                                                                   # the menu, or a second window
    r = press(app, p, 409, d=0.01)
    assert r["error"] == "run.changed" and {"programs", "opts"} <= set(r["detail"].split(","))
    assert app.run is None and not (tmp_path / "out").exists()
    new = plan(app, d=0.01)
    assert new["opts"]["d"] == 0.05                                                # the nearest there is, never "without loss"
    press(app, new, d=0.05)
    made = sorted((tmp_path / "out").glob("*.jxl"))
    assert len(made) == 4 and {engine.probe.ask(op="what", file=str(f))["distance"] for f in made} == {0.05}


def test_001_is_nowhere_cleaned_to_nothing(app, home, tmp_path, monkeypatch):
    """All ways a distance comes in: each option of Convert, the requests of Compare, the settings of the last time."""
    for task in ("masters", "srgb", "phone"):
        for fine in (False, True):
            monkeypatch.setattr(programs, "fine", lambda: fine)
            for d in (0.01, 0.02, 0.029, 0.04):
                assert convert.clean_options(task, {"d": d})["d"] == (round(d, 2) if fine and task == "masters" else 0.05), (task, fine, d)
                assert convert.asked({"d": d})[0] == 0.05 and convert.asked({"d": d}, True)[0] == round(d, 2)
    assert convert.clean_distance(0) == convert.clean_distance(-1) == convert.clean_distance(0.004) == 0
    app.call("settings", {"d": 0.01, "e": 7})
    assert app._load_settings()["d"] == 0.01


# --- its neighbours ----------------------------------------------------------------------------------------------

def test_the_same_is_begun_at_once(app, home, tiffs, idle, tmp_path):
    opened(app, tiffs)
    app.outs["masters"] = str(tmp_path / "out")
    assert press(app, plan(app))["total"] == 4


def other_file(app, tiffs, tmp_path):
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "2.jxl").write_bytes(b"x")


@pytest.mark.parametrize("name,do,ask,why", [
    ("distance", None, {"d": 0.5}, ["opts"]), ("effort", None, {"e": 3}, ["opts"]), ("photos at a time", None, {"lanes": 1}, ["opts"]),
    ("folder", lambda a, s, t: a.outs.update(masters=str(t / "other")), {}, ["out", "photos"]),
    ("kinds", None, {"kinds": ("jpeg",)}, ["photos"]),
    ("a new file at the other end", other_file, {}, ["photos"]),
    ("saved again", lambda a, s, t: write(s / "1.tif", picture(9, w=300, h=200)), {}, ["again:1"]),
    ("only its date", lambda a, s, t: os.utime(s / "1.tif", (1e9, 1e9)), {}, ["again:1"]),
    ("gone", lambda a, s, t: (s / "3.tif").unlink(), {}, ["gone:1"]),
    ("both", lambda a, s, t: ((s / "3.tif").unlink(), (s / "0.tif").unlink(), os.utime(s / "1.tif", (1e9, 1e9))), {}, ["again:1", "gone:2"])])
def test_what_is_other_by_then_is_not_begun(app, home, tiffs, idle, tmp_path, name, do, ask, why):
    opened(app, tiffs)
    app.outs["masters"] = str(tmp_path / "out")
    p = plan(app)
    if do:
        do(app, tiffs, tmp_path)
    r = press(app, p, 409, **ask)
    assert r["error"] == "run.changed" and r["detail"].split(",") == why
    assert app.run is None
    wait_done(app.col)
    kinds = list(ask.pop("kinds", ("tiff",)))                                       # and a second press, for what is said now, begins
    now = post(app, "plan", task="masters", kinds=kinds, opts={"d": 0.1, "e": 7, "lanes": 2, **ask})
    if now["todo"]:
        assert press(app, now, kinds=kinds, **ask)["total"] == now["todo"] == {"a new file at the other end": 3, "gone": 3, "both": 2}.get(name, 4)


def test_a_folder_that_cannot_be_read_is_not_a_folder_without_photos(app, home, tiffs, idle, tmp_path):
    """Unplugged, not deleted: the photos stay on the page, and it goes on when the drive is back."""
    opened(app, tiffs)
    app.outs["masters"] = str(tmp_path / "out")
    p, away = plan(app), tmp_path / "away"
    tiffs.rename(away)
    r = press(app, p, 409)
    assert r["error"] == "run.no_folder" and r["detail"] == str(tiffs) and len(app.col.items) == 4 and app.run is None
    away.rename(tiffs)
    assert press(app, p)["total"] == 4


def test_a_photo_that_was_saved_again_is_another_photo(app, home, tiffs):
    items = opened(app, tiffs)
    a = items[1]
    was, turn = a.thumb(), app.col.turn
    assert app.col.again(items) == (0, 0) and app.col.turn == turn
    write(tiffs / "1.tif", picture(77, light=0.9, w=360, h=200))
    assert app.col.again(items) == (1, 0) and not app.col.done
    b = app.col.items[1]
    wait_done(app.col)
    assert b.id != a.id and b.was == a.id and app.item(a.id) is a and app.item(b.id) is b      # a run that still shows the old one can
    assert (b.w, b.h) == (360, 200) and b.thumb() != was and app.col.turn == turn + 1
    assert [e for e in app.said if e["t"] == "photos"][-1]["items"][1]["was"] == a.id
    assert [i.name for i in app.col.items] == [f"{n}.tif" for n in range(4)]


def test_compare_never_holds_a_new_file_against_the_old_picture(app, home, tiffs):
    it = opened(app, tiffs)[0]
    post(app, "open", id=it.id)
    post(app, "want", id=it.id, d=1, e=7)
    write(tiffs / "0.tif", picture(55, w=420, h=300))
    assert post(app, "want", 409, id=it.id, d=2, e=7)["error"] == "cmp.saved_again"
    new = app.col.items[0]
    assert new.was == it.id
    assert post(app, "open", id=new.id)["id"] == new.id
    post(app, "want", id=new.id, d=2, e=7)
    os.utime(tiffs / "1.tif", (1e9, 1e9))                                           # not opened yet: it is opened as it is now
    assert post(app, "open", 409, id=app.col.items[1].id)["error"] == "cmp.saved_again"
    post(app, "open", id=app.col.items[1].id)


def test_it_is_said_while_film_scans_are_still_looked_for(app, home, tiffs):
    """The page says a distance; for a scan the encoder takes none. Until all are known, it says that they are not."""
    opened(app, tiffs)
    assert not plan(app)["looking"]
    app.col.done = False
    assert plan(app)["looking"] and not plan(app, d=0)["looking"]
    assert not post(app, "plan", task="srgb", kinds=["tiff"])["looking"]


# --- what a run began with -----------------------------------------------------------------------------------------

def test_the_choice_changes_in_the_middle_of_a_run(app, home, tiffs, tmp_path, monkeypatch):
    """Smaller copies start a script for each photo: all by the copy the run began with."""
    new = tmp_path / "libjxl eigen [写真]"
    shutil.copytree(Path(paths.tool("cjxl")).parent, new, ignore=lambda d, n: [x for x in n if x not in ("cjxl.exe", "djxl.exe", "jxlinfo.exe")])
    chosen(home, rest=new)
    opened(app, tiffs)
    app.outs["phone"] = str(tmp_path / "out")
    logs, real = [], engine.run_recompressor

    def one(*a, **k):
        r = real(*a, **k)
        logs.append(Path(r["log"]).read_text("utf-8", "replace"))
        chosen(home)                                                               # the menu, after the first photo
        return r
    monkeypatch.setattr(engine, "run_recompressor", one)
    p = post(app, "plan", task="phone", kinds=["tiff"], opts={"lanes": 1, "long": 320})
    post(app, "run", task="phone", kinds=["tiff"], opts={"lanes": 1, "long": 320}, seen=p["sign"])
    app.run.wait(180)
    assert len(app.run.ok) == 4 == len(logs) and all(f"chosen in jxl-photo: {new}" in x for x in logs)
    assert paths.tool("cjxl") != str(new / "cjxl.exe")                             # and the next one takes what is chosen now


def test_a_choice_of_nothing_is_kept_too(home, tmp_path):
    h = programs.Hold()
    assert h.file(tmp_path) == "" == h.gone() and engine._with("")["JXLPHOTO_PROGRAMS"] == "" and engine._with(None) is None


def test_settings_that_hold_nonsense_start(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    (tmp_path / "data").mkdir()
    for bad in (None, 3, "x", {"a": 1}):
        paths.settings_file().write_text(json.dumps(dict.fromkeys(("recent", "eyes", "open", "works", "hints", "allowed", "origin", "window", "d", "e", "grid", "ahead", "news"), bad)), "utf-8")
        a = server.App(shell.NoShell())
        assert a.settings["recent"] == [] and a.get_state({})["settings"]["recent"] == []
        a.close()


# --- the page ---------------------------------------------------------------------------------------------------------

browser = pytest.mark.skipif(not EdgeShell.find_browser(), reason="needs a browser")


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    d = tmp_path_factory.mktemp("press")
    (d / "Kyoto").mkdir()
    for n in range(3):
        write(d / "Kyoto" / f"{n}.tif", picture(n, w=420, h=300))
    with drive.Session([d / "Kyoto"], data=d / "data", size=(1200, 900)) as s:
        s.js("language('en'); App.state.settings.hinted = true")
        s.wait("App.photos?.done", 60)
        s.dir = d
        yield s
        assert not [x for x in s.log if "409" not in x], s.log


@browser
def test_the_page_says_what_is_other_and_waits_for_a_second_press(page):
    d = page.dir
    page.js("go('convert')")
    page.wait("$('#cv-go') && !$('#cv-go').disabled")
    write(d / "Kyoto" / "1.tif", picture(40, w=300, h=200))
    (d / "Kyoto" / "2.tif").unlink()
    page.click("#cv-go")
    page.wait("$('#cv-other') && !$('#cv-go').disabled")
    said = page.js("$('#cv-other').textContent")
    assert said == "Nothing has started, because something is different now: 1 photo was saved again and 1 photo is no longer there. Look at it again, then press once more."
    assert page.js("Convert.run") is None and not (d / "Kyoto - JXL masters").exists() and page.js("$('#cv-panel .big b').textContent") == "2"
    page.js("language('pt')")
    assert page.js("$('#cv-other').textContent") == "Nada começou, porque algo mudou: 1 foto foi salva de novo e 1 foto não está mais lá. Confira e aperte de novo."
    page.js("language('en')")
    page.wait("!$('#cv-go').disabled && App.photos.done")
    page.click("#cv-go")
    page.wait("Convert.run?.state === 'done'", 120)
    assert page.js("Convert.run.ok") == 2 and page.js("Convert.other_now") is None
    # the grid and Compare have the new one, not the picture of the old
    ids = page.js("App.photos.items.map(i => i.id)")
    page.js("go('photos')")
    assert page.js("$$('#grid .cell').map(c => c.dataset.id)") == ids
    page.js("Convert.showSetup = true; Convert.plan = null")


@browser
def test_a_plan_that_is_not_there_yet_cannot_be_pressed(page):
    page.js("go('convert'); Convert.task = 'masters'; Convert.touched = true; Convert.render()")
    page.wait("$('#cv-go')")
    page.js("window.realPost ??= post; window.let_go = null; post = async (n, b) => { if (n === 'plan') await new Promise(f => (let_go = f)); return realPost(n, b); }; Convert.set('d', 1)")
    page.wait("window.let_go")
    assert page.js("$('#cv-go').disabled")                                          # the words above it are of the choice before
    page.js("Convert.panel()")
    assert page.js("$('#cv-go').disabled")
    page.js("post = realPost; let_go()")
    page.wait("Convert.plan.opts.d === 1 && !Convert.waiting")
    page.js("Convert.set('d', 0.1)")


@browser
def test_each_reason_in_one_sentence(page):
    say = lambda why, was, now, lang="en": page.js(
        f"language('{lang}'); (() => {{ const old = Convert.other_now, p = {{opts: {{d: 0.1}}, out: 'a', todo: 3}}; Convert.other_now = {{was: {{...p, ...{json.dumps(was)}}}, why: {json.dumps(why)}}}; const s = Convert.others({{...p, ...{json.dumps(now)}}}); Convert.other_now = old; return s; }})()")
    s = say(["programs", "opts"], {"opts": {"d": 0.01}}, {"opts": {"d": 0.05}})
    assert "another version of a program is used and distance 0.05 instead of 0.01" in s
    s = say(["programs", "opts"], {"opts": {"d": 0.01}}, {"opts": {"d": 0.05}}, "pt")
    assert "outra versão de um programa é usada e distância 0,05 em vez de 0,01" in s
    assert "2 to convert instead of 3" in say(["photos"], {}, {"todo": 2}) and "another folder" in say(["out"], {}, {"out": "b"})
    assert "the choices on this page" in say(["opts"], {}, {}) and "2 photos were saved again" in say(["again:2"], {}, {})
    page.js("language('en')")


@browser
def test_every_part_of_settings_can_be_seen_at_twice_the_size(page):
    """1000 x 640 at 200 %: none is cut off at the side."""
    page.resize(500, 320, 2)
    try:
        for lang in ("en", "pt"):
            page.js(f"language('{lang}'); go('settings')")
            assert page.js("$$('#st-nav button').every(b => { const r = b.getBoundingClientRect(), n = $('#st-nav').getBoundingClientRect(); return r.right <= Math.min(innerWidth, n.right) + 1 && r.left >= 0; }) && $('#st-nav').scrollWidth <= $('#st-nav').clientWidth + 1")
    finally:
        page.js("language('en'); go('photos')")
        page.resize(1200, 900)


@browser
@needs_old
def test_the_checks_sequence_in_the_page(tmp_path):
    (tmp_path / "home").mkdir()
    (tmp_path / "in").mkdir()
    for n in range(2):
        write(tmp_path / "in" / f"{n}.tif", picture(n, w=420, h=300))
    chosen(tmp_path / "home", masters=OLD)
    with drive.Session([tmp_path / "in"], data=tmp_path / "data", env={"USERPROFILE": str(tmp_path / "home"), "JXLPHOTO_PROGRAMS": None}) as s:
        s.js("language('en'); App.state.settings.hinted = true")
        s.wait("App.photos?.done && Programs.fine", 90)
        s.js("go('convert'); Convert.touched = true; Convert.typing = true; Convert.set('d', 0.01)")
        s.wait("Convert.plan?.opts.d === 0.01 && !Convert.waiting", 60)
        assert "Distance 0.01" in s.js("$('#cv-panel').innerText")
        chosen(tmp_path / "home")
        s.js("$('#cv-go').click()")
        s.wait("$('#cv-other') && !$('#cv-go').disabled && Convert.plan.opts.d === 0.05", 90)
        say = s.js("$('#cv-panel').innerText")
        assert "Distance 0.05" in say and "distance 0.05 instead of 0.01" in say and "another version" in say
        time.sleep(1)
        assert s.js("Convert.run") is None and not (tmp_path / "in - JXL masters").exists()
        assert s.js("[Convert.opts.masters.d, $('#cv select').value, Convert.plan.opts.d]") == [0.05, "0.05", 0.05] or s.js("$('#cv .distance').value") == "0.05"
        s.js("$('#cv-go').click()")
        s.wait("Convert.run?.state === 'done'", 120)
        assert s.js("Convert.run.opts.d") == 0.05 and s.js("Convert.run.ok") == 2
