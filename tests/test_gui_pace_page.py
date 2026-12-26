"""How much of the computer to use, as the page shows it (gui/web/pace.js): one control in three places,
the sentence after a press in a run, the two numbers behind the choice, and Settings, "Performance"."""
import json
import os
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import pace, parts, paths  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt" or not EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs a browser and the tools")
THREE = {"light": [2, "low"], "normal": [8, "normal"], "full": [16, "normal"]}
KNOWN = {"limit": True, "share": 1.0, "which": "both", "copies": None}


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    from PIL import Image
    d = tmp_path_factory.mktemp("page")
    (d / "in").mkdir()
    r = np.random.default_rng(1)
    for n in range(24):
        Image.fromarray(r.integers(90, 160, (900, 1200, 3), np.uint8)).save(d / "in" / f"{n:02}.jpg", quality=70)
    with drive.Session([d / "in"], data=d / "data", size=(1200, 900)) as s:
        s.js("language('en'); App.state.settings.hinted = true")
        s.wait("App.photos?.done && App.about")
        s.data = d / "data"
        yield s
        assert not [x for x in s.log if "409" not in x], s.log


def lit(page, box):
    return page.js(f"[$$('{box} .seg')[0]].map(s => [$$('button', s).map(b => b.textContent), $('.on', s)?.textContent])[0]")


def saved(page):
    return json.loads((page.data / "settings.json").read_text("utf-8"))["computer"]


def test_one_control_in_convert_and_settings(page):
    page.js("go('convert')")
    page.wait("Convert.plan && !Convert.waiting")
    page.js("$('#cv details').open = true")
    assert not page.js("$$('#cv input[type=range]').some(x => x.getAttribute('aria-label') === t('cv.lanes'))")       # the slider is gone
    assert lit(page, "#cv .pace") == [["Light", "Normal", "Maximum"], "Normal"]
    assert page.js("$('#cv .pace small').textContent") == "Fast. If something stutters meanwhile, choose Light." and not page.js("$('#cv .numbers')")
    page.click("#cv .pace [data-how=light]")
    assert page.js("$('#cv .pace small').textContent") == "Slower. The computer stays free for you."
    page.wait("!Pace.sent && !Convert.waiting && !$('#cv-go').disabled")
    assert page.js("Convert.plan.opts.lanes === Pace.now.three.light[0]") and saved(page)["how"] == "light"
    page.click("#cv .pace .more")
    n, most = page.js("[Pace.now.n, Pace.now.most]")
    assert page.js("$('#cv .count').innerText.replace(/\\s+/g, ' ').trim()") == f"– {n} + up to {most}" and page.js("$('#cv .numbers select').value") == "low"
    page.js("Settings.open('pace')")
    assert lit(page, "#pace-box") == [["Light", "Normal", "Maximum"], "Light"] and page.js("!!$('#pace-box .numbers')")
    page.click("#pace-box [data-how=full]")
    page.wait("!Pace.sent")
    assert saved(page)["how"] == "full" and page.js("$('#pace-box .pace small').textContent") == "Fastest. Everything else on the computer gets slow."
    page.js("go('convert')")
    assert lit(page, "#cv .pace")[1] == "Maximum"
    page.wait("Convert.plan && !Convert.waiting")


def test_numbers_of_ones_own_and_back(page):
    page.js("go('convert'); Pace.details = true")
    page.wait("Convert.plan && !Convert.waiting")
    page.js("$('#cv details').open = true; Pace.choose({how: 'normal'})")
    page.wait("!Pace.sent && !Convert.waiting")
    n, most = page.js("[Pace.now.n, Pace.now.most]")
    if most < n + 3:
        pytest.skip("too few cores here for a number of its own")
    page.js("{ const by = () => $$('#cv .by')[1].click(); by(); by() }")                    # faster than the server answers
    assert lit(page, "#cv .pace") == [["Light", "Normal", "Maximum", "Custom"], "Custom"]
    assert page.js("$('#cv .pace small').textContent") == f"{n + 2} photos at a time, normal priority."
    page.js("{ const s = $('#cv .numbers select'); s.value = 'below'; s.dispatchEvent(new Event('change')) }")
    page.wait("!Pace.sent && !Convert.waiting")
    assert page.js("$('#cv .pace small').textContent") == f"{n + 2} photos at a time, below normal priority."
    assert (saved(page)["how"], saved(page)["n"], saved(page)["priority"]) == ("own", n + 2, "below") and page.js("Convert.plan.opts.lanes") == n + 2
    page.js("$$('#cv .by')[0].click(); $$('#cv .by')[0].click()")
    page.js("{ const s2 = $('#cv .numbers select'); s2.value = 'normal'; s2.dispatchEvent(new Event('change')) }")
    page.wait("!Pace.sent && !Convert.waiting")
    assert lit(page, "#cv .pace") == [["Light", "Normal", "Maximum"], "Normal"] and saved(page)["how"] == "normal"      # its numbers again: that one lights up
    page.js("App.state.computer = {...Pace.now, n: 1, most: 1}; Pace.draw()")
    assert page.js("$$('#cv .by').map(b => b.disabled)") == [True, True]
    page.js("post('computer').then(c => Pace.take(c))")
    page.wait(f"Pace.now.n === {n}")


@pytest.mark.parametrize("screen,box", [("convert", "#cv"), ("settings", "#pace-box")])
def test_the_keyboard_stays_on_the_same_control(page, screen, box):
    """"Custom" comes in front of the others with the first press: the second one must not hit a neighbour."""
    page.js("Pace.details = true; Pace.choose({most: 16}); Pace.choose({how: 'normal'}); go('%s'); $('#cv details').open = true" % screen)
    page.wait("!Pace.sent && !Convert.waiting")
    n, most = page.js("[Pace.now.n, Pace.now.most]")
    if most < n + 3:
        pytest.skip("too few cores here for a number of its own")
    page.js("Pace.draw(); $$('%s .by')[1].focus()" % box)
    for k in range(3):
        page.key(" ")
        assert page.js("[Pace.now.n, document.activeElement.getAttribute('aria-label')]") == [n + k + 1, "One photo more"]
    page.js("$('%s [data-how=own]').focus()" % box)
    page.js("Pace.choose({how: 'light'})")
    assert page.js("document.activeElement.dataset.how") == "light"                    # it is gone: the one that is lit
    page.js("Pace.choose({how: 'normal'}); Pace.details = false; Pace.draw()")
    page.wait("!Pace.sent && !Convert.waiting")


def settings(page, about=True, **x):
    page.js("Pace.typing = false; window.wasAbout ??= App.about; App.about = %s; App.state.computer = {...Pace.now, ...%s}; go('settings'); Pace.settings()"
            % ({True: "wasAbout", None: "null", False: "{broken: 'x'}"}[about], json.dumps({"how": "normal", "n": 8, "priority": "normal", "three": THREE, "most": 16, "most_is": 0, "usual": 16, "cores": 32, "memory": KNOWN, **x})))
    return page.js("""(() => { const l = $$('#pace-box > .line'), on = i => $('.ctl .seg .on', l[i])?.textContent ?? null, s = i => $('select', l[i]);
        return {names: l.map(x => $('b', x).textContent), end: [...$$('.seg button', l[1]).map(b => b.textContent)], end_on: on(1), typed: $('#pace-most')?.value ?? null, limit: on(2), share: s(3).selectedOptions[0].textContent, shares: [...s(3).options].map(o => o.textContent),
            which: s(4).selectedOptions[0].textContent, whiches: [...s(4).options].map(o => o.textContent), dim: l.map(x => x.classList.contains('dim')), off: [s(3).disabled, s(4).disabled], unknown: $('#pace-unknown')?.textContent ?? '', copies: $('#pace-copies')?.textContent ?? '', why: $('small', l[1]).textContent}; })()""")


def test_settings_say_what_holds(page):
    v = settings(page)
    assert v["names"] == ["How much of the computer to use", "Photos at a time, at most", "Limit by the free memory", "How much of the free memory to use", "Which memory to count"]
    assert (v["end"], v["end_on"], v["typed"]) == (["16", "32, all", "Other"], "16", None) and v["why"].endswith("This computer has 32 threads.")
    assert (v["limit"], v["share"], v["which"], v["dim"], v["off"]) == ("Yes", "100%", "The smaller of the two", [False] * 5, [False, False])
    assert v["whiches"] == ["Only the RAM", "The RAM and the space on the disk", "The smaller of the two"] and v["shares"] == ["50%", "60%", "70%", "80%", "90%", "100%", "120%", "150%", "200%"]
    v = settings(page, most=24, most_is=24, memory={**KNOWN, "limit": False, "share": 0.75, "which": "commit"})
    assert (v["end_on"], v["typed"], v["limit"], v["share"], v["which"]) == ("Other", "24", "No", "75%", "The RAM and the space on the disk")
    assert v["dim"] == [False, False, False, True, True] and v["off"] == [True, True] and "75%" in v["shares"]
    v = settings(page, most=32, most_is="all")
    assert v["end_on"] == "32, all"
    v = settings(page, most=8, usual=8, cores=8)                                       # no more cores than the usual end: one choice less
    assert (v["end"], v["end_on"]) == (["8, all", "Other"], "8, all")
    v = settings(page, memory={**KNOWN, "copies": {"share": 0.5, "which": "physical"}})
    assert v["copies"] == "This is what your settings say for masters. For copies they say: 50%, Only the RAM. Use this for copies too"
    assert settings(page, memory={**KNOWN, "copies": {"share": 0, "which": "both"}})["copies"].endswith("For copies they say: no limit. Use this for copies too")


def test_what_is_not_known_is_no_answer(page):
    nothing = {"limit": None, "share": None, "which": None, "copies": None}
    v = settings(page, about=None, memory=nothing)
    assert v["limit"] is None and v["unknown"] == "Reading what is set now…" and v["dim"][3:] == [True, True]
    v = settings(page, about=False, memory=nothing)
    assert v["limit"] is None and v["unknown"] == "What is set now could not be read."
    page.js("App.about = wasAbout; post('computer').then(c => { Pace.take(c); window.told = 1; })")
    page.wait("window.told")


def test_one_share_for_both_with_one_press(page):
    try:
        settings(page, memory={**KNOWN, "share": 0.5, "which": "commit", "copies": {"share": 1.2, "which": "both"}})
        page.js("window.sent = []; window.realPost = post; post = async (p, b = {}) => { sent.push(b); return realPost(p, b); }; $('#pace-both').click()")
        page.wait("!Pace.sent")
        assert page.js("sent[0]") == {"share": 0.5, "which": "commit"}
        settings(page, memory={**KNOWN, "limit": False, "copies": {"share": 1.2, "which": "both"}})
        page.js("sent.length = 0; $('#pace-both').click()")
        page.wait("!Pace.sent")
        assert page.js("sent[0]") == {"limit": False}
        assert page.js("$('#pace-copies')") is None
    finally:
        page.js("post = realPost; Pace.choose({share: 1}); Pace.choose({which: 'both'}); Pace.choose({limit: true})")
        page.wait("!Pace.sent")


def test_the_buttons_have_a_frame_in_high_contrast(page):
    page.cdp("Emulation.setEmulatedMedia", features=[{"name": "forced-colors", "value": "active"}])
    try:
        settings(page)
        page.js("Pace.details = true; Pace.settings()")
        assert page.js("$$('#pace-box .by').map(b => getComputedStyle(b).borderTopWidth)") == ["1px", "1px"]
    finally:
        page.cdp("Emulation.setEmulatedMedia", features=[])
        page.js("Pace.details = false")


def test_settings_are_taken_and_kept(page):
    page.js("go('settings'); post('computer').then(c => { Pace.take(c); Pace.settings(); window.told2 = 1; })")
    page.wait("window.told2")
    cores = page.js("Pace.now.cores")
    page.js("{ const s = $$('#pace-box select').at(-2); s.value = '1.2'; s.dispatchEvent(new Event('change')) }")
    page.wait("!Pace.sent")
    assert saved(page)["share"] == 1.2
    page.js("$$('#pace-box .line')[1].querySelector('[data-v=other]').click()")
    assert page.js("document.activeElement.id") == "pace-most"
    page.js("{ const m = $('#pace-most'); m.value = '3'; m.dispatchEvent(new Event('change')) }")
    page.wait("!Pace.sent")
    assert saved(page)["most"] == min(3, cores) and page.js("[Pace.now.most, $('#pace-most').value]") == [min(3, cores), str(min(3, cores))]
    page.js("$$('#pace-box .line')[1].querySelector('[data-v=all]').click()")
    page.wait("!Pace.sent")
    assert page.js("Pace.now.most") == cores and not page.js("$('#pace-most')")
    page.js("Pace.choose({most: Pace.now.usual}); Pace.choose({share: 1}); Pace.choose({limit: false}); Pace.choose({limit: true})")
    page.wait("!Pace.sent")
    assert saved(page) == pace.USUAL                                                   # as the scripts say, and nothing of one's own


# --- the page of a run ---------------------------------------------------------------------------------------

RUN = {"state": "running", "task": "masters", "folder": "E:/x", "active": [], "last": [], "total": 99, "done": 9, "progress": 0.1, "in": 0, "out": 0, "need": 0, "ok": 9,
       "lanes": 8, "asked": 8, "left": 1500, "rate": 12, "at": "", "opts": {}, "spent": 60, "failed_n": 0, "kept_n": 0, "skipped_n": 0}
PACE = {"how": "normal", "n": 8, "priority": "normal", "three": THREE, "most": 16, "now": 8, "at": 8, "phase": "", "turned": False, "pressed": False, "measuring": False}


@pytest.mark.parametrize("p,en,pt", [
    ({}, "Fast. If something stutters meanwhile, choose Light.", "Rápido. Se algo engasgar enquanto isso, escolha Leve."),
    ({"how": "own", "n": 14, "priority": "low"}, "14 photos at a time, low priority.", "14 fotos por vez, prioridade baixa."),
    ({"how": "own", "n": 1, "priority": "low"}, "1 photo at a time, low priority.", "1 foto por vez, prioridade baixa."),
    ({"how": "light", "n": 2, "priority": "low", "pressed": True, "turned": True, "phase": "ending"}, "Low priority from now. The 8 at work finish; after that, 2 at a time.",
     "Prioridade baixa desde já. As 8 em andamento terminam; depois, 2 por vez."),
    ({"how": "own", "n": 5, "pressed": True, "phase": "ending"}, "The 8 at work finish; after that, 5 at a time.", "As 8 em andamento terminam; depois, 5 por vez."),
    ({"how": "light", "n": 2, "priority": "low", "pressed": True, "phase": "steady"}, "2 photos at a time, low priority.", "2 fotos por vez, prioridade baixa."),
    ({"how": "full", "n": 16, "pressed": True, "turned": True, "phase": "more"}, "Normal priority from now. Checking whether the memory holds 16 at a time…", "Prioridade normal desde já. Vendo se a memória livre comporta 16 por vez…"),
    ({"now": 4, "phase": "few"}, "4 at a time now: little free memory.", "4 por vez agora: pouca memória livre."),
    ({"now": 5, "phase": "few", "why": "room", "drive": "C:"}, "5 at a time now: little room on drive C for files needed only for a moment.", "5 por vez agora: pouco espaço no disco C para os arquivos usados só por um momento."),
    ({"how": "light", "priority": "low", "pressed": True, "turned": True, "phase": "last"}, "Low priority from now. The last photos have begun: only the priority still changes.",
     "Prioridade baixa desde já. As últimas fotos já começaram: só a prioridade ainda muda."),
    ({"phase": "stopping"}, "No other photo begins: only the priority still changes.", "Nenhuma outra foto começa: só a prioridade ainda muda."),
    ({"phase": "stopping", "pressed": True, "turned": True, "priority": "below"}, "Below normal priority from now.", "Prioridade abaixo do normal desde já."),
])
def test_the_sentence_says_what_is_true_now(page, p, en, pt):
    page.js("go('convert')")
    try:
        for lang, says in (("en", en), ("pt", pt)):
            page.js("App.lang = '%s'; Convert.run = %s; Convert.showSetup = false; $('#cv').className = ''; Convert.render()" % (lang, json.dumps({**RUN, "pace": {**PACE, **p}})))
            assert page.js("$('#run-pace small').textContent") == says and page.js("$('#run-note').textContent") == ""
        fixed = p.get("phase") in ("stopping", "last")
        page.js("Pace.details = true; Pace.run(Convert.run)")
        assert page.js("$$('#run-pace .by').map(b => b.disabled)") == [fixed or p.get("n", 8) <= 1, fixed or p.get("n", 8) >= 16] and page.js("$('#run-pace select').disabled") is False
        assert page.js("$$('#run-pace .seg button').length") == (4 if p.get("how") == "own" else 3)
    finally:
        page.js("App.lang = 'en'; Pace.details = false; Convert.run = null; Convert.showSetup = true; $('#cv').className = ''; Convert.render()")


def test_the_time_that_is_left_after_a_press(page):
    page.js("go('convert')")
    show = lambda **r: page.js("App.lang = '%s'; Convert.run = %s; Convert.showSetup = false; $('#cv').className = ''; Convert.render(); $('#cv .left').firstChild.textContent"
                               % (r.pop("lang", "pt"), json.dumps({**RUN, "rate": None, **r, "pace": {**PACE, **r.get("pace", {})}})))
    try:
        assert show() == "Faltam cerca de 25 minutos"
        assert show(left=None, pace={"pressed": True, "measuring": True}) == "Medindo o novo ritmo…"
        assert show(left=None, pace={"pressed": True, "measuring": True}, lang="en") == "Measuring the new pace…"
        assert show(pace={"pressed": True}) == "Faltam cerca de 25 minutos neste ritmo" and show(pace={"pressed": True}, lang="en") == "About 25 minutes left at this pace"
        assert show(left=60, pace={"pressed": True}) == "Falta cerca de 1 minuto neste ritmo"
        assert show(left=None, active=page.js("App.photos.items.slice(0, 3).map(i => ({id: i.id, name: i.name}))"), pace={"pressed": True, "measuring": True, "phase": "last"}) == "Terminando as 3 fotos já começadas"
        assert show(left=None, pace={"pressed": True, "measuring": True, "phase": "last"}) == "Quase pronto"      # never "the 0 photos"
        assert show(left=None, state="stopping", pace={"phase": "stopping"}) == "Quase pronto"
        assert show(left=None, state="paused", pace={"pressed": True, "measuring": True}) == "Em pausa"
    finally:
        page.js("App.lang = 'en'; Convert.run = null; Convert.showSetup = true; $('#cv').className = ''; Convert.render()")


@pytest.mark.parametrize("size,text", [((1200, 860), 1), ((1000, 640), 1), ((1000, 640), 1.17), ((1200, 860), 2), ((1000, 480), 1)])
def test_pause_and_stop_stay_in_reach(page, size, text):
    page.resize(*size)
    page.js("go('convert'); Pace.details = true; document.documentElement.style.setProperty('--t', %s)" % text)
    try:
        for lang in ("en", "pt"):
            page.js("App.lang = '%s'; Convert.run = %s; Convert.showSetup = false; $('#cv').className = ''; Convert.render()"
                    % (lang, json.dumps({**RUN, "pace": {**PACE, "how": "own", "n": 14, "priority": "below", "pressed": True, "turned": True, "phase": "ending"}})))
            box = page.js("""(() => { const r = s => $(s).getBoundingClientRect(), p = $('#run-pace'); return {stop: r('#run-stop').bottom, pause: r('#run-pause').top, pace: r('#run-pace').bottom, first: r('#cv-panel h2').top, scroll: r('#cv-panel .scroll').height,
                wide: p.scrollWidth <= p.clientWidth + 1, reach: p.scrollHeight - p.clientHeight, may: getComputedStyle(p).overflowY}; })()""")
            assert box["stop"] <= size[1] and box["pace"] <= box["pause"] and box["first"] >= 0 and box["scroll"] > 60 and box["wide"], (lang, box)
            assert box["reach"] <= 1 or box["may"] == "auto"
    finally:
        page.resize(1200, 900)
        page.js("App.lang = 'en'; document.documentElement.style.removeProperty('--t'); Pace.details = false; Convert.run = null; Convert.showSetup = true; $('#cv').className = ''; Convert.render()")


EDGES = """(() => { const right = e => e.getBoundingClientRect().right, b = $('BOX .ctl.pace'), all = r => Math.max(...$$('button, small, output, select, span', r).map(right));
    return {own: right(b), page: right($('BOX')), far: all(b), box: all($('.numbers', b)) - right($('.numbers', b))}; })()"""


@pytest.mark.parametrize("size,text", [((1200, 860), 1), ((1000, 640), 1), ((1000, 640), 1.17), ((1200, 860), 2)])
def test_nothing_is_cut_off_in_convert_and_settings(page, size, text):
    page.resize(*size)
    page.js("go('convert'); Convert.showSetup = true; Convert.run = null; Convert.render(); Pace.details = true; document.documentElement.style.setProperty('--t', %s)" % text)
    try:
        for lang in ("en", "pt"):
            for box, screen in (("#cv", "convert"), ("#pace-box", "settings")):
                page.js("App.lang = '%s'; go('%s'); $('#cv details').open = true; App.state.computer = {...Pace.now, how: 'own', n: 14, most: 16, priority: 'below'}; Pace.draw()" % (lang, screen))
                out = page.js(EDGES.replace("BOX", box))
                assert out["far"] <= out["own"] + 1 and out["own"] <= out["page"] + 1 and out["box"] <= 0, (lang, screen, out)
    finally:
        page.resize(1200, 900)
        page.js("App.lang = 'en'; document.documentElement.style.removeProperty('--t'); Pace.details = false; post('computer').then(c => { Pace.take(c); window.told3 = 1; }); go('convert')")
        page.wait("window.told3")


def test_a_press_and_a_look_leave_the_others_elements(page):
    """The list of the ways stays the same elements when the choice changes, and a look at a way leaves the choice alone."""
    page.js("Pace.details = true; go('convert'); Convert.showSetup = true; Convert.run = null; Convert.render(); $('#cv details').open = true")
    page.wait("!Convert.waiting && $('#ways-open') && Ways.info")
    page.js("$('#ways-open').click(); Pace.draw(); window.mine = $$('.goes button, .goes b, .goes div'); window.its = $$('#cv .ctl.pace button, #cv .ctl.pace select, #cv .ctl.pace output'); window.many = $('#cv .count output').textContent")
    assert page.js("mine.length > 15 && its.length > 6")
    page.js("Ways.peek(8)")
    page.wait("Ways.peeked")
    assert page.js("its.every(e => e.isConnected) && $('#cv .count output').textContent === many")
    page.js("Ways.unpeek(); Pace.choose({how: 'light'})")
    page.wait("!Pace.sent && !Convert.waiting")
    assert page.js("mine.every(e => e.isConnected)") and page.js("$('#cv .ctl.pace .on').dataset.how") == "light"
    page.js("$('#ways-close').click(); Pace.details = false; Pace.choose({how: 'normal'})")
    page.wait("!Pace.sent && !Convert.waiting")


def test_a_list_that_is_open_is_not_made_anew(page):
    page.js("go('convert'); Pace.details = true")
    draw = "Convert.run = %s; Convert.showSetup = false; $('#cv').className === 'running' || ($('#cv').className = ''); Convert.render()"
    try:
        page.js("$('#cv').className = ''; " + draw % json.dumps({**RUN, "pace": PACE}))
        page.js("window.sel = $('#run-pace select'); sel.focus()")
        page.js(draw % json.dumps({**RUN, "done": 10, "pace": PACE}))
        assert page.js("sel === $('#run-pace select') && sel.isConnected && document.activeElement === sel")
        page.js(draw % json.dumps({**RUN, "done": 11, "pace": {**PACE, "phase": "few", "now": 3}}))
        assert page.js("document.activeElement === $('#run-pace select')")              # another sentence: the keyboard stays on the same control
    finally:
        page.js("Pace.details = false; Convert.run = null; Convert.showSetup = true; $('#cv').className = ''; Convert.render()")


def test_changed_by_hand_while_it_runs(page):
    """The real thing: masters of 24 JPEGs, pressed with the mouse; the remembered choice stays."""
    page.js("Pace.details = false; Pace.choose({n: 2}); Pace.choose({priority: 'below'}); go('convert'); Convert.task = 'phone'; Convert.touched = true; Convert.opts.phone.format = 'jpeg'; Convert.render()")
    page.wait("!Pace.sent && !Convert.waiting && Convert.plan?.task === 'phone' && !$('#cv-go').disabled")
    was = saved(page)
    page.click("#cv-go")
    page.wait("Convert.busy && Convert.run.done >= 1", 60)
    assert page.js("[Convert.run.pace.n, Convert.run.pace.priority, Convert.run.pace.how]") == [2, "below", "own"]
    page.click("#run-pace [data-how=light]")
    page.wait("Convert.run.pace.priority === 'low'")
    assert lit(page, "#run-pace") == [["Light", "Normal", "Maximum"], "Light"] or page.js("Convert.run.pace.how") == "own"
    page.click("#run-pace .more")
    page.click("#run-pace .count .by:last-of-type")
    page.wait("Convert.run.pace.pressed && Convert.run.pace.n === 3 || !Convert.busy")
    page.click("#run-pace [data-how=normal]")
    page.wait("!Convert.busy", 120)
    assert page.js("[Convert.run.ok, Convert.run.failed_n]") == [24, 0] and saved(page) == was
    page.js("Convert.showSetup = true; Convert.plan = null; Convert.render()")
    assert page.js("Pace.now.priority") == "below"
    page.js("Pace.choose({how: 'normal'})")
    page.wait("!Pace.sent")


# --- Sync -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("lang,first,second", [("en", "Low priority in Windows: the computer stays free for you.", "Normal priority in Windows."), ("pt", "Prioridade baixa no Windows: o computador fica livre para você.", "Prioridade normal no Windows.")])
def test_sync_has_the_priority_alone(page, lang, first, second):
    from test_gui_page import at_work
    page.js("window.wasToday ??= Today.s; window.sent = []; window.realPost ??= post; post = async (p, b = {}) => { sent.push([p, b]); return Today.s; }; go('today')")
    try:
        def show(p, **k):
            d = at_work(**{"bar": {}, **k})
            d["routine"]["priority"] = p
            page.js("App.lang = '%s'; Go.seen = 0; Today.set(%s)" % (lang, json.dumps(d)))
            return page.js("$('#sync-pace small')?.textContent ?? null")
        light, normal, own = (parts.words()["pace." + k][lang] for k in ("light", "normal", "own"))
        assert show("low").startswith(first) and lit(page, "#sync-pace") == [[light, normal], light]
        assert show("below") and lit(page, "#sync-pace") == [[light, normal, own], own]
        assert show("normal").startswith(second) and lit(page, "#sync-pace") == [[light, normal], normal] and not page.js("$('#sync-pace .by, #sync-pace select')")
        assert not re.search(r"\b(preset|script|list)", show("normal"))                 # also where nobody ever saw one
        page.click("#sync-pace [data-how=light]")
        page.wait("sent.some(x => x[0] === 'routine')")
        assert page.js("sent.find(x => x[0] === 'routine')") == ["routine", {"do": "pace", "priority": "low"}]
        assert show(None, dry=True) is None                                            # a look is not touched
    finally:
        page.js("post = realPost; App.lang = 'en'; Today.set(wasToday); go('photos')")


def test_the_words_of_a_choice_are_all_there():
    w = set(parts.words())
    for p in pace.PRIORITIES:
        assert {f"pace.is.{p}", f"pace.p.{p}", f"pace.from.{p}", f"pace.sync.{p}"} <= w
    assert {f"pace.which.{k}" for k in pace.WHICH} <= w and {f"pace.{k}.why" for k in ("light", "normal", "full")} <= w
