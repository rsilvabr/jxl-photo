"""The push on the page of Compare: two, four or six stops, what is said of them, and the way to a hard place (gui/push.py,
places.py, web/compare.js)."""
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from test_gui_deeper import night, picture, write
from test_gui_light import browser, needs

from gui import push
from gui.dev import drive

pytestmark = [needs, browser]


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    d = tmp_path_factory.mktemp("in")
    write(d / "night.tif", night())
    write(d / "day.tif", picture(1, light=0.7, noise=300, w=1600, h=1200))
    with drive.Session([d], data=tmp_path_factory.mktemp("data"), size=(1200, 860)) as s:
        s.wait("App.photos?.done && App.about", 60)
        s.js("language('en'); App.state.settings.hinted = true")
        yield s
        assert not [x for x in s.log if "409" not in x], s.log


def opened(s, name):
    s.js(f"language('en'); Compare.setPush(''); Compare.up = 'e'; Compare.pushed(); go('compare'); Compare.open(App.photos.items.find(i => i.name === '{name}').id)")
    s.wait(f"Compare.photo?.name === '{name}' && !Compare.opening && Compare.r?.score != null && Compare.view.ready", 120)
    s.js("Compare.view.fit(false)")


text = lambda s, css: s.js(f"$({json.dumps(css)}).innerText")


def test_the_page_and_the_program_know_the_same_pushes(page):
    ups = page.js("Object.keys(UP)")
    assert {k: float(page.js(f"UP[{json.dumps(k)}]")) for k in ups} == push.STOPS and page.js("$$('#push-n option').map(o => o.value)") == ups
    assert set(push.KINDS) == {"", "s", *ups, *(k + "s" for k in ups)}
    for lang in ("en", "pt"):
        page.js(f"language('{lang}')")
        says = [page.js(f"pushSays({json.dumps(k)})") for k in push.KINDS[1:]]
        assert len(set(says)) == len(says) and not [x for x in says if "push." in x or "{" in x or "undefined" in x], says
    page.js("language('en')")


def test_the_button_the_arrow_and_the_keys(page):
    s = page
    opened(s, "night.tif")
    key = lambda k, shift=False: (s.js(f"document.body.dispatchEvent(new KeyboardEvent('keydown', {{ key: '{k}', shiftKey: {str(shift).lower()}, bubbles: true }}))"), s.js("Compare.push"))[1]
    click = lambda k: (s.js(f"$('#push [data-push={k}]').click()"), s.js("Compare.push"))[1]
    assert text(s, "#push [data-push=e]") == "+2 stops" and [click("e"), click("s"), click("e"), click("s")] == ["e", "es", "s", ""]
    s.js("$('#push-n').value = 'e4'; $('#push-n').dispatchEvent(new Event('change', { bubbles: true }))")
    assert (s.js("Compare.push"), text(s, "#push [data-push=e]"), s.js("$('#push [data-push=e]').getAttribute('aria-pressed')")) == ("e4", "+4 stops", "true")
    assert [click("e"), click("e")] == ["", "e4"]                          # off, and on again with the last number
    s.js("document.activeElement?.blur()")
    assert [key("p"), key("p"), key("p"), key("p")] == ["s", "e4s", "", "e4"]
    assert [key("P", True), key("P", True), key("P", True)] == ["e6", "e", "e4"]
    s.js("$('#push [data-push=s]').click()")
    assert key("P", True) == "e6s"                                         # the shadows stay as they were


def test_what_is_said_of_four_and_six_stops(page):
    s = page
    far = "Hardly any edit goes this far: a difference here is no reason against a file."
    opened(s, "night.tif")
    score = s.js("[Compare.r.score, $('#verdict').innerText]")
    for how, said in (("e", False), ("e4", True), ("e6s", True), ("s", False)):
        s.js(f"Compare.setPush('{how}')")
        s.wait("Compare.view.ready", 60)
        s.js("Compare.toHard() && 0")
        s.wait(f"Compare.hard?.how === '{how}' && !Compare.view.anim && Compare.view.ready", 60)
        s.wait("Compare.view.burnt < 0.5", 10)
        assert (far in text(s, "#pushed")) is said and "not in the verdict" in text(s, "#pushed"), how
        assert s.js("Compare.view.scale") >= 2 and text(s, "#worst-go").startswith("Hard place 1 of ")
    assert s.js("[Compare.r.score, $('#verdict').innerText]") == score    # the verdict never hears of it
    s.js("Compare.setPush('')")
    assert "ard place" not in text(s, "#worst-go") and s.js("$('#pushed').hidden")
    opened(s, "day.tif")                                                   # nothing dark in it, and all of it white after the push
    s.js("Compare.setPush('e6')")
    s.wait("Compare.view.ready && Compare.view.burnt > 0.9", 60)
    s.wait("$('#pushed').innerText.includes('burnt out')", 10)
    s.js("$('#pushed .link').click()")
    s.wait("!$('#toast').hidden && $('#toast').innerText.includes('no dark place')", 60)
    s.wait("Compare.worst === 0", 10)                                      # then where the verdict looked


def test_nothing_runs_over_in_a_narrow_window(page):
    s = page
    opened(s, "night.tif")
    over = "(() => { const b = $('#bar').getBoundingClientRect(), v = $('#view').getBoundingClientRect(), p = $('#pushed').getBoundingClientRect(); return [$$('#bar > *').filter(x => x.offsetParent && x.getBoundingClientRect().right > b.right + 1).map(x => x.id), p.left >= v.left && p.right <= v.right && p.height < 90 && p.width > 250]; })()"
    try:
        for size in ((1440, 900), (1000, 700), (860, 640)):
            s.resize(*size)
            for lang in ("en", "pt"):
                for how in ("e", "e4", "e6s"):
                    s.js(f"language('{lang}'); Compare.setPush('{how}')")
                    time.sleep(0.15)
                    assert s.js(over) == [[], True], (size, lang, how)
    finally:
        s.resize(1200, 860)
        s.js("language('en'); Compare.setPush('')")


def test_the_blind_test_goes_to_a_hard_place_too(page):
    """At six stops the verdict's worst part may be all white: there X and Y would be the same whatever the file is."""
    s = page
    opened(s, "night.tif")
    s.js("Compare.photo.hard = {}; Compare.hard = null; Compare.setPush('e6')")
    s.wait("Compare.view.ready && Compare.r?.full", 60)
    s.js("Blind.start()")
    s.wait("Blind.on", 60)
    at = s.js("[Compare.view.x, Compare.view.y, Compare.photo.hard.e6[0]]")
    assert abs(at[0] - at[2][0]) < 2 and abs(at[1] - at[2][1]) < 2 and s.js("Blind.how") == "e6"
    s.js("Blind.leave(); Compare.setPush('')")


def test_the_words_of_the_steps_say_how_far(page):
    """By the measure with the program's own files, the first number held for nearly all of ten photos, the second for seven or more."""
    s = page
    opened(s, "night.tif")
    for lang in ("en", "pt"):
        s.js(f"language('{lang}')")
        for d, n in ((0.05, "5 stops"), (0.1, "4 stops"), (0.3, "2 {} 3 stops"), (0.5, "1 {} 2 stops")):
            s.js(f"Compare.d = {d}; Compare.paint()")
            assert n.format({"en": "to", "pt": "a"}[lang]) in text(s, "#step-says") and s.js("$('#step-says').dataset.tip") == "tip.stands", (lang, d)
        s.js("Compare.d = 1; Compare.paint()")
        assert "stop" not in text(s, "#step-says") and s.js("$('#step-says').dataset.tip ?? null") is None
    s.js("language('en'); Compare.d = 0.1; Compare.paint()")
