"""Compare on a slow computer: are the other distances worked out while one looks
at this one? The table of what decides it, and that the distance looked at is
always made."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
pytest.importorskip("imagecodecs")

from gui import ahead, compare, paths, server, shell  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_server import wait_done  # noqa: E402



def photo(path):
    """A quiet one, that any distance can hold."""
    from PIL import Image
    y, x = np.mgrid[0:240, 0:320]
    Image.fromarray(np.stack([x // 2 + 40, y // 2 + 60, (x + y) // 4 + 30], -1).astype(np.uint8)).save(path)


GB = 1 << 30
GOOD = {"threads": 32, "free": 40 * GB, "battery": False, "took": 3.0}
TABLE = [                                                    # what is another than GOOD; "auto" says
    ({}, True, ""),
    ({"took": None}, True, ""),                              # nothing measured yet: not a reason
    ({"threads": 8}, True, ""), ({"threads": 7}, False, "threads"), ({"threads": 2}, False, "threads"),
    ({"free": 4 * GB}, True, ""), ({"free": 4 * GB - 1}, False, "memory"),
    ({"battery": True}, False, "battery"),
    ({"took": 20.0}, True, ""), ({"took": 20.1}, False, "slow"),
    ({"threads": 4, "battery": True, "free": GB, "took": 99.0}, False, "threads"),      # what does not change is said first
    ({"battery": True, "free": GB, "took": 99.0}, False, "battery"),
    ({"free": GB, "took": 99.0}, False, "memory"),
]


@pytest.mark.parametrize("more,on,why", TABLE)
def test_what_decides(more, on, why):
    now = {**GOOD, **more}
    assert ahead.decide("auto", **now) == (on, why)
    assert ahead.decide("always", **now) == (True, "")
    assert ahead.decide("never", **now) == (False, "never")


def test_the_time_is_remembered_for_the_computer_the_size_and_a_while(tmp_path, monkeypatch):
    now, real = [1_800_000_000.0], ahead.computer
    monkeypatch.setattr(ahead.time, "time", lambda: now[0])
    f = tmp_path / "speed.json"
    s = ahead.Speed(f)
    assert s.took(45_000_000, 7) is None and s.last() is None
    s.keep(45_000_000, 7, 31.0)
    now[0] += 60
    s.keep(1_000_000, 7, 0.5)
    again = ahead.Speed(f)                                    # the next start of the program
    assert again.took(45_000_000, 7) == again.took(48_000_000, 7) == again.took(33_000_000, 7) == 31.0
    assert again.took(100_000_000, 7) is None
    assert again.took(1_000_000, 7) == 0.5 == again.last() and again.took(12_000_000, 7) is None and again.took(45_000_000, 9) is None
    s.keep(45_000_000, 7, 8.0)                                # measured again: the computer had been busy
    assert s.took(45_000_000, 7) == 8.0
    monkeypatch.setattr(ahead, "computer", lambda: "another one")
    assert ahead.Speed(f).took(45_000_000, 7) is None
    monkeypatch.setattr(ahead, "computer", real)
    now[0] += ahead.FRESH + 1
    assert ahead.Speed(f).took(45_000_000, 7) is None         # after a while it is asked anew
    f.write_text('{"x": 3, "' + ahead.computer() + '": [1]}', "utf-8")
    assert ahead.Speed(f).took(45_000_000, 7) is None and ahead.Speed(f).last() is None


def test_the_battery_can_be_asked():
    assert ahead.battery() in (True, False)


# --- in Compare --------------------------------------------------------------------------------------------------

@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(ahead, "battery", lambda: True)       # so "auto" says no, whatever this computer is
    monkeypatch.setattr(compare, "CPUS", 32)
    monkeypatch.setattr(compare, "free_memory", lambda: 40 * GB)
    photo(tmp_path / "a.png")
    a = server.App(shell.NoShell())
    a.said = []
    a.compare.notify = a.said.append
    a.open_paths([str(tmp_path / "a.png")])
    wait_done(a.col)
    a.id = a.col.items[0].id
    a.call("open", {"id": a.id})
    yield a
    a.close()


def until(f, seconds=90):
    end = time.time() + seconds
    while not f():
        assert time.time() < end
        time.sleep(0.02)


def made(a):
    return {d for (d, _), r in a.compare.photos[a.id].results.items() if r.size}


@pytest.mark.parametrize("choice", ["auto", "never"])
def test_only_the_distance_looked_at(app, choice):
    app.call("settings", {"ahead": choice})
    for n, d in enumerate((1, 5, 0), 1):
        app.call("want", {"id": app.id, "d": d, "e": 3})
        until(lambda: app.compare.photos[app.id].result(float(d), 3).score is not None)
        time.sleep(0.5)
        assert len(made(app)) == n and float(d) in made(app)
    r = app.call("ahead", {})
    assert (r["choice"], r["on"], r["why"], r["all"]) == (choice, False, "battery" if choice == "auto" else "never", "")


def test_all_of_them_once_for_this_photo(app):
    app.call("want", {"id": app.id, "d": 1, "e": 3})
    until(lambda: app.compare.photos[app.id].result(1.0, 3).score is not None)
    r = app.call("ahead", {"do": "all", "id": app.id})
    assert r["all"] == app.id and not r["on"]
    until(lambda: made(app) == set(compare.stops_for(app.compare.current.item)), 200)
    with pytest.raises(server.Problem):
        app.call("ahead", {"do": "all", "id": "c9-9"})


def test_always(app):
    app.call("settings", {"ahead": "always"})
    app.call("want", {"id": app.id, "d": 1, "e": 3})
    until(lambda: made(app) == set(compare.stops_for(app.compare.current.item)), 200)


def test_never_ends_what_nobody_looks_at(app):
    app.call("settings", {"ahead": "always"})
    app.call("want", {"id": app.id, "d": 1, "e": 3})
    c, killed = app.compare, []

    class Child:
        def kill(self):
            killed.append(1)
    until(lambda: made(app) == set(compare.stops_for(app.compare.current.item)) and not c.jobs, 200)
    p = c.photos[app.id]

    def at_work(d, ahead):
        j = compare.Job(p, d, 3, ahead)
        j[0] = Child()
        return j
    with c.cond:
        c.jobs = [at_work(15.0, True), at_work(1.0, True), at_work(2.0, True)]       # the one looked at goes on
        c.choose("never")
        assert killed == [1, 1] and [j.killed for j in c.jobs] == [True, False, True]
        c.jobs = []


def test_the_choice_is_kept_and_only_a_known_one(app):
    for bad in ("x", 3, None, ["auto"]):
        app.call("settings", {"ahead": bad})
        assert app.settings["ahead"] == app.compare.choice == "auto"
    app.call("settings", {"ahead": "never"})
    assert json.loads(paths.settings_file().read_text("utf-8"))["ahead"] == "never"
    b = server.App(shell.NoShell())
    assert b.compare.choice == "never" == b.get_state({})["ahead"]["choice"]
    b.close()


def test_the_time_is_measured_on_the_one_looked_at(app, monkeypatch):
    real, took = app.compare._convert, []
    monkeypatch.setattr(app.compare.speed, "keep", lambda *a: took.append(a))
    monkeypatch.setattr(app.compare, "_convert", lambda *a: time.sleep(0.4) or real(*a))
    app.call("want", {"id": app.id, "d": 1, "e": 3})
    until(lambda: app.compare.photos[app.id].result(1.0, 3).score is not None)
    assert len(took) == 1 and took[0][:2] == (320 * 240, 3) and took[0][2] >= 0.4
    app.call("want", {"id": app.id, "d": 0, "e": 3})          # without loss it always takes long
    until(lambda: app.compare.photos[app.id].result(0.0, 3).score is not None)
    app.call("ahead", {"do": "all", "id": app.id})
    until(lambda: made(app) == set(compare.stops_for(app.compare.current.item)), 200)
    assert len(took) == 1


def test_of_a_jpeg_its_own_steps_are_made(app, tmp_path):
    """Neither 0.3 nor 0.7: they are not on its list (compare.js: OF_JPEG)."""
    from PIL import Image
    y, x = np.mgrid[0:240, 0:320]
    Image.fromarray(np.stack([x // 2 + 40, y // 2 + 60, (x + y) // 4 + 30], -1).astype(np.uint8)).save(tmp_path / "j.jpg", quality=95)
    app.open_paths([str(tmp_path / "j.jpg")])
    wait_done(app.col)
    app.id = app.col.items[0].id
    app.call("open", {"id": app.id})
    app.call("want", {"id": app.id, "d": 0, "e": 3})
    app.call("ahead", {"do": "all", "id": app.id})
    until(lambda: made(app) >= {0, 0.5, 1, 2, 5, 10, 15}, 200)
    time.sleep(1)
    assert made(app) == {0, 0.5, 1, 2, 5, 10, 15}


# --- on the page -------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def page(tmp_path_factory):
    if not EdgeShell.find_browser():
        pytest.skip("needs a browser")
    d = tmp_path_factory.mktemp("ahead")
    photo(d / "a.png")
    with drive.Session([d], data=d / "data", size=(1440, 1000)) as s:
        s.js("language('en'); App.state.settings.hinted = true; window.realPost = post; window.sent = []")
        s.wait("App.photos?.done")
        yield s
        assert not [x for x in s.log if "409" not in x], s.log


WHY = {"threads": ("processor", "processador"), "memory": ("memory", "memória"), "battery": ("battery", "bateria"), "slow": ("31 seconds", "31 segundos")}


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_the_row_in_settings(page, lang):
    page.js(f"post = async (n, b) => (n === 'ahead' ? App.ahead : realPost(n, b)); language('{lang}'); go('settings')")
    try:
        n = lang == "pt"
        say = lambda **k: page.js("(() => { take = %s; App.ahead = {choice: 'auto', on: true, why: '', s: 31, all: '', ...take}; Compare.ahead(); return [$('#ahead-now').hidden, $('#ahead-now').textContent, $('#set-ahead .on').dataset.v]; })()".replace("take = %s", "const take = %s") % json.dumps(k))
        assert say() == [False, ("On this computer now: yes.", "Neste computador, agora: sim.")[n], "auto"]
        for why, words in WHY.items():
            hidden, text, on = say(on=False, why=why)
            assert not hidden and words[n] in text and text.startswith(("On this computer now: no", "Neste computador, agora: não")[n]) and on == "auto"
        for choice in ("always", "never"):
            assert say(choice=choice, on=choice == "always", why="")[0::2] == [True, choice]
        assert "undefined" not in page.js("$('#st-cmp').textContent") and page.js("$$('#set-ahead button').map(b => b.textContent)") == (["Automatic", "Always", "Never"], ["Automático", "Sempre", "Nunca"])[n]
    finally:
        page.js("post = realPost; language('en')")


def test_a_choice_in_settings_is_sent(page):
    page.js("go('settings')")
    page.click("#set-ahead [data-v=never]")
    page.wait("App.ahead.choice === 'never' && $('#set-ahead .on').dataset.v === 'never'")
    page.click("#set-ahead [data-v=auto]")
    page.wait("App.ahead.choice === 'auto'")


def test_the_link_by_the_ladder(page):
    page.js("realPost('settings', {ahead: 'never'})")
    page.js("go('compare')")
    page.wait("App.ahead.choice === 'never' && Compare.r?.score != null", 200)
    page.wait("!$('#all-steps').hidden")
    assert page.js("$('#all-steps').textContent") == "Work out all" and page.js("$('#ladder button .s').textContent") == ""      # no "later": nobody makes it
    page.click("#all-steps")
    page.wait("$('#all-steps').hidden")
    page.wait("[...$$('#ladder button')].every(b => /\\d/.test($('.s', b).textContent) && !b.classList.contains('about'))", 200)
    page.js("App.ahead = {...App.ahead, all: ''}; Compare.paint()")
    assert page.js("$('#all-steps').hidden")                  # nothing is missing


ALONE = """(() => {
  window.kept = [new Map(Compare.results), new Map(Compare.about)]; window.id = Compare.photo.id;
  App.ahead = {...App.ahead, on: false, all: ''}; Compare.about.clear();
  for (const d of Compare.stops) if (d !== Compare.d) Compare.results.delete(Compare.key(d));
  window.tell = (kind, d, more) => emit(kind, {id: window.id, d, e: Compare.e, ...more});
  Compare.paint();
})()"""
ROWS = """Array.from($$('#ladder button')).map(b =>
  [+b.dataset.d, $('.s', b).textContent, b.classList.contains('about'), Math.round(b.getBoundingClientRect().height)])"""
HUGE = 100 << 20                                              # far more than the photo itself


@pytest.mark.parametrize("lang,width", [("en", 1440), ("pt", 1280)])
def test_an_estimate_is_shown_until_the_exact_size_and_nothing_goes_by_it(page, lang, width):
    """Quieter, with its sign; the page decides nothing by it, and no line moves when the exact size comes."""
    page.js("realPost('settings', {ahead: 'never'})")
    page.js("go('compare')")
    page.wait("App.ahead.choice === 'never' && Compare.r?.score != null", 200)
    page.resize(width, 900)
    page.js(f"language('{lang}')")
    page.js(ALONE)
    try:
        use, on = page.js("$('#use').textContent + $('#use').disabled"), page.js("Compare.d")
        page.js(f"Compare.stops.forEach(d => tell('size_about', d, {{size: {HUGE}}}))")
        page.js("emit('size_about', {id: 'c9-9', d: 0, e: Compare.e, size: 5e6})")       # of another photo
        got = page.js(ROWS)
        assert [r[2] for r in got] == [r[0] != on for r in got]
        assert all(("≈" in r[1]) == r[2] and ("100" in r[1]) == r[2] for r in got), got
        assert page.js("!$('#about-key').hidden && $('#about-key').textContent") == {"en": "≈ about", "pt": "≈ cerca de"}[lang]
        assert page.js("Compare.stops.every(d => d === Compare.d || !Compare.measured(d) && !Compare.idle(d))")
        assert page.js("Compare.free()?.size || 0") < HUGE and page.js("!$('#all-steps').hidden")
        assert page.js("$('#use').textContent + $('#use').disabled") == use
        page.js("Compare.stops.filter(d => d !== Compare.d).forEach(d => tell('result', d, {state: 'done', size: 5000 - 100 * d, parts: [], worst: []}))")
        after = page.js(ROWS)
        assert not any(r[2] or "≈" in r[1] for r in after) and page.js("$('#about-key').hidden")
        assert [r[3] for r in after] == [r[3] for r in got]
        page.js(f"tell('size_about', 5, {{size: {HUGE}}})")                               # one that comes too late
        assert page.js(ROWS) == after
    finally:
        page.js("[Compare.results, Compare.about] = window.kept; language('en'); Compare.paint()")
        page.resize(1440, 1000)
