"""Whatever can be pressed while a run goes on is taken: with a real pointer that is held for a moment, and with Space,
while 25 small photos a second go through and the server tells of each of them. A button that is another element by the time
it is let go does nothing, and one that has moved away under the pointer neither.

| page                | pressed                                                        |
|---|---|
| a run of Convert    | the choice, Details, one photo more, Pause, Stop, Stop now     |
| Sync, bringing up to date | the priority, Stop, Stop now, a folder of a row          |
| Sync, a look        | Stop                                                           |
| another page        | the bar at the bottom                                          |
"""
import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_pace_page import PACE, RUN  # noqa: E402
from test_gui_page import at_work  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt" or not EdgeShell.find_browser(), reason="needs a browser")
HELD = (0.06, 0.1, 0.14)


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    with drive.Session([], data=tmp_path_factory.mktemp("page") / "data", size=(1200, 900)) as s:
        s.wait("App.about")                                                          # (it is followed by a question of the page itself)
        s.js("App.state.settings.hinted = true; window.sent = []; window.realPost = post; window.wasToday = Today.s")
        yield s
        s.js("clearInterval(window.flow); post = realPost; Convert.run = null; Today.set(wasToday)")
        assert not [x for x in s.log if "409" not in x and "404" not in x], s.log


# The server's part: a photo every 40 ms, each told twice, as it begins and as it is made; and the sentence of the choice
# is longer or shorter each time, as when photos at work end one by one. A press is noted, and takes hold as it would.
CONVERT = """(() => { clearInterval(window.flow); sent.length = 0; let k = 0; const st = window.st = %s;
  post = async (p, b = {}) => { sent.push([p, b]); if (b.do === 'pace') st.pace = {...st.pace, how: b.how ?? 'own', n: b.n ?? st.pace.three[b.how]?.[0] ?? st.pace.n, pressed: true};
    if (b.do === 'pause') st.state = 'paused'; if (b.do === 'resume') st.state = 'running'; if (b.do === 'cancel') { st.state = 'stopping'; st.pace.phase = 'stopping'; } return structuredClone(st); };
  App.lang = 'pt'; Pace.details = false; go('convert'); Convert.showSetup = false; $('#cv').className = ''; Convert.run = structuredClone(st); Convert.render();
  window.flow = setInterval(() => { k++; st.done = 9 + (k >> 1); st.pace.at = 7 + k %% 2; if (st.state === 'running') { st.pace.phase = k %% 6 < 3 ? 'ending' : 'steady'; st.pace.pressed = true; st.pace.turned = k %% 6 < 3; } Convert.news(structuredClone(st)); }, 20); })()"""


def held(page, css, seconds):
    x, y = page.js(f"(() => {{ const r = $({json.dumps(css)}).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()")
    page.down(x, y)
    time.sleep(seconds)
    page.up(x, y)
    time.sleep(0.12)


def space(page, css, seconds=0.08):
    page.js(f"$({json.dumps(css)}).focus()")
    page.cdp("Input.dispatchKeyEvent", type="keyDown", key=" ", windowsVirtualKeyCode=32, text=" ", code="Space")
    time.sleep(seconds)
    page.cdp("Input.dispatchKeyEvent", type="keyUp", key=" ", windowsVirtualKeyCode=32, code="Space")
    time.sleep(0.12)


def convert(page, **p):
    page.js(CONVERT % json.dumps({**RUN, "total": 9999, "pace": {**PACE, **p}}))
    time.sleep(0.2)


@pytest.mark.parametrize("how", ["pointer", "space"])
def test_the_choice_in_a_run_of_convert(page, how):
    convert(page)
    lost = []
    for k in range(18):
        want = ("light", "full", "normal")[k % 3]
        n = page.js("sent.length")
        held(page, f"#run-pace [data-how={want}]", HELD[k % len(HELD)]) if how == "pointer" else space(page, f"#run-pace [data-how={want}]")
        got = page.js(f"sent.slice({n}).map(x => x[1])")
        if got != [{"do": "pace", "how": want}]:
            lost.append((k, want, got))
    assert not lost
    page.js("clearInterval(flow)")


def test_also_when_the_buttons_have_to_say_another_thing(page):
    """The end of the number, and what the three stand for, change under the pressed button."""
    convert(page)
    page.js("window.turn = setInterval(() => { st.pace.most = st.pace.most === 16 ? 17 : 16; }, 30)")
    for k in range(9):
        want, n = ("light", "full", "normal")[k % 3], page.js("sent.length")
        held(page, f"#run-pace [data-how={want}]", HELD[k % len(HELD)])
        assert page.js(f"sent.slice({n}).map(x => x[1].how)") == [want], k
    page.js("clearInterval(turn); clearInterval(flow)")


@pytest.mark.parametrize("size", [(1200, 900), (1000, 640), (1400, 900)])
@pytest.mark.parametrize("priority", ["low", "normal", "below"])
def test_no_sentence_moves_the_buttons(page, size, priority):
    page.resize(*size)
    convert(page, priority=priority, how="own", n=2)
    page.js("clearInterval(flow)")
    try:
        for lang in ("pt", "en"):
            tops = set()
            for phase, turned, pressed in (("", False, False), ("ending", True, True), ("ending", False, True), ("steady", False, True), ("more", True, True), ("few", False, True), ("last", True, True), ("last", False, True)):
                page.js("App.lang = '%s'; Object.assign(st.pace, %s); Convert.news(structuredClone(st))" % (lang, json.dumps({"phase": phase, "turned": turned, "pressed": pressed, "at": 16, "n": 14, "now": 14})))
                tops.add(page.js("$('#run-pace .seg').getBoundingClientRect().top"))
            assert len(tops) == 1, (lang, tops)
    finally:
        page.resize(1200, 900)


@pytest.mark.parametrize("how", ["pointer", "space"])
def test_details_and_one_photo_more(page, how):
    convert(page)
    press = lambda css, k: held(page, css, HELD[k % len(HELD)]) if how == "pointer" else space(page, css)
    for k in range(6):
        was = page.js("Pace.details")
        press("#run-pace .more", k)
        assert page.js("Pace.details") != was, k
    page.js("Pace.details = true; Pace.run(Convert.run)")
    for k in range(6):
        n = page.js("Convert.run.pace.n")
        press(f"#run-pace .count .by:{'last' if k % 2 else 'first'}-of-type", k)
        assert page.js("Convert.run.pace.n") == n + (1 if k % 2 else -1), k
    page.js("clearInterval(flow)")


def test_a_list_that_is_open_stays_the_same_element(page):
    convert(page, how="own", n=5)
    page.js("Pace.details = true; Pace.run(Convert.run); window.sel = $('#run-pace select'); sel.focus(); window.changes = 0; new MutationObserver(() => changes++).observe(sel, {childList: true, subtree: true, attributes: true, characterData: true})")
    page.js("window.said = new Set(); window.watch = setInterval(() => said.add($('#run-pace small').textContent), 15)")
    time.sleep(1.5)
    assert page.js("sel.isConnected && document.activeElement === sel && !changes") and page.js("said.size") >= 2       # only the sentence speaks
    page.js("clearInterval(watch); clearInterval(flow)")


def test_pause_stop_and_stop_now(page):
    for t in HELD:
        convert(page)
        held(page, "#run-pause", t)
        held(page, "#run-pause", t)
        assert page.js("sent.map(x => x[1].do)") == ["pause", "resume"]
        held(page, "#run-stop", t)
        held(page, "#run-stop", t)                                                     # a second click at once is not another word
        assert page.js("sent.map(x => x[1].do)") == ["pause", "resume", "cancel"] and page.js("$('#run-stop').textContent") == "Parar já"
        page.wait("!$('#run-stop').disabled", 3)
        held(page, "#run-stop", t)
        assert page.js("sent.map(x => x[1].do)") == ["pause", "resume", "cancel", "cancel_now"]
    page.js("clearInterval(flow)")


# --- Sync: the server tells five times a second at the most; here more often

SYNC = """(() => { clearInterval(window.flow); sent.length = 0; let k = 0; const st = window.st = %s;
  post = async (p, b = {}) => { sent.push([p, b]); if (b.do === 'pace') st.routine.priority = b.priority; if (b.do === 'stop') st.routine.stopping = true; return structuredClone(st); };
  App.lang = 'pt'; Go.seen = 0; go('today'); Today.set(structuredClone(st));
  window.flow = setInterval(() => { k++; const b = st.routine.bar; b.a = 1240 + k; b.x = b.a / 3500; b.rate = 20 + k %% 40; if (st.routine.now) st.routine.now.need = k; Today.set(structuredClone(st)); }, 40); })()"""


def sync(page, **k):
    d = at_work(**{"bar": {}, **k})
    d["routine"]["priority"] = None if k.get("dry") else "normal"
    for p in d["presets"]:
        p["lines"] = [{"key": "k", "n": 1, "s": {"s": "never"}, "off": False}]
    page.js(SYNC % json.dumps(d))
    time.sleep(0.2)


@pytest.mark.parametrize("how", ["pointer", "space"])
def test_sync_while_it_brings_up_to_date(page, how):
    press = lambda css, t: held(page, css, t) if how == "pointer" else space(page, css)
    sync(page)
    for k in range(12):
        want, n = ("light", "normal")[k % 2], page.js("sent.length")
        press(f"#sync-pace [data-how={want}]", HELD[k % len(HELD)])
        assert page.js(f"sent.slice({n}).map(x => x[1])") == [{"do": "pace", "priority": "low" if want == "light" else "normal"}], k
    for t in HELD:
        sync(page)
        press("#go-stop", t)
        assert page.js("sent.map(x => x[1].do)") == ["stop"], t
        page.wait("$('#go-stop-now') && !$('#go-stop-now').disabled", 5)
        press("#go-stop-now", t)
        assert page.js("sent.map(x => x[1].do)") == ["stop", "stop_now"], t
    page.js("clearInterval(flow)")


def test_a_look_of_sync_is_stopped(page):
    for t in HELD:
        sync(page, dry=True)
        held(page, "#look-stop", t)
        assert page.js("sent.map(x => x[1].do)") == ["stop"], t
    page.js("clearInterval(flow)")


def test_the_folder_of_a_row(page):
    sync(page)
    css = page.js("(() => { const b = $$('#td-cards button').filter(x => x.offsetParent && !x.disabled && /folder|pasta/i.test(x.getAttribute('aria-label') || x.title || x.dataset.tip || '')); window.folder = b.at(-1); if (!folder) return ''; folder.id = 'the-folder'; folder.scrollIntoView({block: 'center'}); return '#the-folder'; })()")
    assert css, page.js("$('#td-cards').innerHTML.slice(0, 1500)")
    for t in HELD:
        n = page.js("sent.length")
        held(page, css, t)
        assert page.js(f"sent.slice({n}).map(x => x[0])") == ["reveal"], t
    page.js("clearInterval(flow)")


def test_the_bar_on_another_page(page):
    for t in HELD:
        convert(page)
        page.js("go('history')")
        held(page, "#runbar button span", t)
        assert page.js("App.screen") == "convert", t
    page.js("clearInterval(flow)")
