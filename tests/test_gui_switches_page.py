"""What the page of Sync makes of lines that are off (gui/web/switches.js): the
switches, the words, and that no sentence and no tick says "all" beside them."""
import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import lines, parts, paths, routine  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_lines import AT, EVENTS, FIVE, YEARS, public, rows_of  # noqa: E402
from test_gui_quick import an_answer  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
ALL = r"(?<!not )(?<!nem )\b(everything|all of it|all folders|tudo|todas)\b"


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    if not EdgeShell.find_browser():
        pytest.skip("needs a browser")
    with drive.Session([], data=tmp_path_factory.mktemp("page") / "data", size=(1440, 1100)) as s:
        s.wait("App.about", 120)                     # (what the scripts say of themselves comes seconds later, and the page then asks something by itself: it would stand in `sent`)
        s.js("App.state.settings.hinted = true; go('today'); window.wasToday = Today.s; window.sent = []; window.realPost = post; post = async (p, b = {}) => { sent.push([p, b]); return window.next || Today.s; }; Events.ask = () => {}")      # (the question before a run asks whether a folder got another name)
        yield s
        s.js("post = realPost; Today.set(wasToday)")
        assert not [x for x in s.log if "409" not in x and "400" not in x], s.log


def result(say="good", off=0, n=4, **k):
    r = {"state": "ok", "say": say, "total": {"todo": 3, "over": 0, "same": 9, "corrupt": 0, "err": 0}, "spent": 9, "said": [], "left_out": [], "folders": n - off, "at": AT, "rows": [], "items": [], "ran": False, "whole": not off, **k}
    return {**r, "off": off, "of_rows": n} if off else r


def heads(ps):
    out = []
    for p in ps:
        us = {}
        for x, row in zip(p["lines"], p["rows"]):
            us.setdefault(x.get("unit", x["key"]), (p.get("units") or {}).get(x.get("unit"), row)["src"])
        out.append({"name": p["name"], "units": us})
    return lines.heads(out)


def of(off=None, every=(), can=True, results=None, problem=False, steps_off=None, **k):
    """What the server says, with these lines off: {preset: [their places]}; every: presets that are off as a whole."""
    d = public(**k)
    off = {n: list(v) for n, v in (off or {}).items()}
    for p in d["presets"]:
        some = off.get(p["name"], []) if p["name"] not in every else list(range(len(p["rows"])))
        off[p["name"]] = some
        for i in some:
            p["lines"][i]["off"] = True
            if "now" in p["lines"][i]:
                p["lines"][i]["now"] = {"s": "off"}
        p.update(off=len(some), all_off=len(some) == len(p["rows"]), to_come=p["name"] not in every, switches="sum of " + p["name"], unseen=[], most=None, swaps={"n": ((results or {}).get(p["name"], {}).get("total") or {}).get("over", 0), "of": 0, "seen": False})
    d.update(switches={"problem": problem, "can": can}, warns=[], results=results or {}, folders=heads(d["presets"]))
    if d["routine"]:
        r = d["routine"]
        names = [p["name"] for p in d["presets"] if off[p["name"]]]
        r.update(off=[{"name": n, "src": [d["presets"][[p["name"] for p in d["presets"]].index(n)]["rows"][i]["src"] for i in off[n]], "all": n in every, "n": len(FIVE[n])} for n in names], came=[], warns=[])
        for s in r["steps"]:
            if s["result"]:
                k_ = len(off[s["name"]])
                n = len(FIVE[s["name"]])
                s["result"] = result("off" if k_ == n else "some" if k_ else "good", k_, n, **({"state": "off", "total": None} if k_ == n else {}))
    return d


def show(s, lang="en", opened=(), d=None, **k):
    s.js("App.lang = '%s'; App.state.settings.open = %s; Lines.left = false; Lines.shut = {at: 0, names: new Set()}; Go.seen = 0; Go.asked = null; Go.sure.clear(); Quick.closed = 0; sent.length = 0; window.next = null; Today.set(%s)"
         % (lang, json.dumps(list(opened)), json.dumps(d or of(**k))))


def text(s, css):
    """What can be read there. A line of a card is laid out only when it comes into view
    (content-visibility), so in the frame that brings it innerText is still empty."""
    return s.js("new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok))).then(() => ($(%s)?.innerText || '').replace(/\\s+/g, ' ').trim())" % json.dumps(css))


# --- the switches ------------------------------------------------------------------------------------------

def test_a_switch_on_every_line_and_one_for_all(page):
    show(page, "pt", opened=["MASTERS", "JPEG"], off={"MASTERS": [1]})
    assert page.js("$$('[data-card=MASTERS] .ln .sw').map(b => [b.getAttribute('role'), b.getAttribute('aria-checked'), b.getAttribute('aria-label')])") == [
        ["switch", "true" if n != 1 else "false", f"MASTERS 202{4 + n}"] for n in range(4)]
    assert page.js("[$('[data-card=MASTERS] .opener .sw'), $('[data-card=JPEG] .opener .sw')].map(b => [b.getAttribute('role'), b.getAttribute('aria-checked')])") == [["checkbox", "mixed"], ["switch", "true"]]
    assert [x[2] for x in rows_of(page, "MASTERS")][1] == "Desligada" and page.js("$('[data-open=MASTERS]').textContent") == "4 pastas · 1 desligada"
    page.click("[data-card=MASTERS] .ln li:nth-child(2) .sw")
    page.click("[data-card=MASTERS] .ln li:nth-child(3) .sw")
    page.click("[data-card=MASTERS] .opener .sw")
    page.click("[data-card=JPEG] .opener .sw")
    key = [lines.key(r) for r in FIVE["MASTERS"]]
    assert page.js("sent") == [["lines", {"set": [{"name": n, "keys": k, "on": on}]}] for n, k, on in (("MASTERS", [key[1]], True), ("MASTERS", [key[2]], False), ("MASTERS", None, True), ("JPEG", None, False))]
    show(page, "pt", off={"MASTERS": [1], "SRGB": [0, 1]})
    assert text(page, "#sw-note") == "2 pastas desligadas, em 2 etapas · Ligar todas"  # 2025 is one folder, off in both
    page.click("#sw-all")
    assert page.js("sent") == [["lines", {"do": "all_on"}]]
    show(page, "pt")
    assert page.js("!$('#sw-note')")                                                     # nothing is said while all are on


def test_the_click_shows_what_the_server_says(page):
    show(page, opened=["MASTERS"])
    page.js("window.next = %s" % json.dumps(of(off={"MASTERS": [0]})))
    page.click("[data-card=MASTERS] .ln li:nth-child(1) .sw")
    page.wait("$('[data-card=MASTERS] .ln .sw').getAttribute('aria-checked') === 'false'")
    show(page, opened=["MASTERS"])
    page.js("post = async () => { throw Object.assign(new Error('x'), { key: 'sw.not_written' }); }")
    try:
        page.click("[data-card=MASTERS] .ln li:nth-child(1) .sw")
        page.wait("!$('#toast').hidden")
        assert page.js("$('[data-card=MASTERS] .ln .sw').getAttribute('aria-checked')") == "true" and "can't write down" in text(page, "#toast")
    finally:
        page.js("$('#toast').hidden = true; post = async (p, b = {}) => { sent.push([p, b]); return window.next || Today.s; }")


def test_the_keyboard_goes_from_switch_to_switch(page):
    show(page, opened=["MASTERS"], was={"MASTERS": [{"s": "never"}] * 4})
    assert page.js("[$$('.ln [tabindex=\"0\"]').length, $('.ln [tabindex=\"0\"]').className]") == [1, "sw"]
    page.js("$('.ln [tabindex=\"0\"]').focus(); window.at = () => { const a = document.activeElement, li = a.closest('li'); return li && [[...li.parentNode.children].indexOf(li), a.className]; }")
    for key, code, want in (("ArrowDown", 40, [1, "sw"]), ("ArrowRight", 39, [1, "ico"]), ("ArrowLeft", 37, [1, "sw"]), ("End", 35, [3, "sw"])):
        page.key(key, code=code)
        assert page.js("at()") == want, key
    page.key(" ")
    page.wait("sent.length")
    assert page.js("sent")[0][1]["set"][0]["keys"] == [lines.key(FIVE["MASTERS"][3])] and page.js("at()") == [3, "sw"]


@pytest.mark.parametrize("how", ["run", "other", "quick", "problem"])
def test_locked_while_anything_is_at_it(page, how):
    d = of(now={} if how == "run" else None, problem=how == "problem")
    if how == "other":
        d["other"] = {"dry": False, "now": None, "steps": [], "stopping": False}
    if how == "quick":
        d["quick"] = {"on": True, "phase": "list", "news": {}, "error": None, "took": None, "answer": None}
    show(page, opened=["MASTERS"], d=d)
    assert page.js("$$('.sw:not([hidden])').length") > 4 and page.js("$$('.sw:not([hidden])').every(b => b.disabled)")


def test_an_older_jxl_photo_has_no_switches_and_one_sentence(page):
    show(page, "pt", opened=["MASTERS"], can=False)
    assert page.js("$$('.sw:not([hidden])').length") == 0 and "3.0.0" in text(page, "#sw-old") and page.js("$('.ln.can')") is None
    show(page, "pt", opened=["MASTERS"], can=False, off={"MASTERS": [1]})                # something is off from before
    assert "Ligar todas" in text(page, "#sw-note")
    page.js("Go.open(['MASTERS'])")
    assert "não sabe deixar pastas de fora" in text(page, "#td-panel") and page.js("$('#look-first').disabled && !$('#go-start')")


def test_a_preset_only_for_the_menu_has_none(page):
    d = of()
    d["presets"][0]["why"] = ["today.why.deletes"]
    show(page, opened=["MASTERS", "SRGB"], d=d)
    assert page.js("['MASTERS', 'SRGB'].map(n => $$(`[data-card=${n}] .sw:not([hidden])`).length)") == [0, 5]


def test_a_stranger_with_one_folder_sees_todays_page(page):
    d = public(presets={"MASTERS": YEARS[:1]})
    d["presets"][0].update(off=0, all_off=False, to_come=True, switches="x", unseen=[], most=None)
    d.update(switches={"problem": False, "can": False}, warns=[])
    show(page, d=d)
    assert page.js("$$('.sw:not([hidden]), .n-off, .offs, #sw-old').length") == 0


# --- what a line says -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["en", "pt"])
def test_the_words_of_a_line(page, lang):
    d = of(off={"MASTERS": [1], "SRGB": [2]}, was={"MASTERS": [{"s": "none", "at": AT}, {"s": "todo", "todo": 40, "over": 0, "at": AT}, {"s": "none", "at": AT}, {"s": "never", "fresh": True}]})
    src = [r["src"] for r in YEARS]
    d["presets"][0]["lines"][2]["new"] = d["presets"][0]["lines"][3]["new"] = True
    d["presets"][0]["lines"][2]["bare"] = [["SRGB", src[2]]]
    d["presets"][0]["lines"][1]["quick"] = {"s": "told", "n": 50, "new": 12, "again": 0, "dim": 0, "at": AT}
    d["presets"][2]["lines"][1]["dry"] = [["MASTERS", src[1]]]
    assert d["presets"][2]["name"] == "SRGB"
    show(page, lang, opened=["MASTERS", "SRGB"], d=d)
    got = page.js("$$('[data-card=MASTERS] .ln > li').map(li => [$('.st b', li).textContent, $('.st em', li)?.textContent || ''])")
    assert got == ([["Nothing new", ""], ["Off, by date: 12 new", ""], ["Nothing new, new", "SRGB is off"], ["New in the list, not looked at yet", ""]] if lang == "en" else
                   [["Nada novo", ""], ["Desligada, pela data: 12 novas", ""], ["Nada novo, nova", "SRGB desligada"], ["Nova na lista, ainda não vista", ""]])
    assert page.js("$$('[data-card=SRGB] .ln > li').map(li => !!$('.tick', li))") == [True, False, False, True]             # fed by one that is off; off
    tip = page.js("$('[data-card=SRGB] .ln li:nth-child(2) .st').title")
    assert tip.startswith("MASTERS 2025 is off: SRGB can only copy the masters that already exist there." if lang == "en" else "MASTERS 2025 está desligada: em SRGB só entram cópias dos masters que já existem.")
    assert ("40 to make" if lang == "en" else "40 para fazer") in page.js("$('[data-card=MASTERS] .ln li:nth-child(2) .st').title")          # what was known of it is a hint
    page.js("Lines.left = true; Today.render()")
    assert page.js("$$('[data-card=SRGB] .ln > li').map(li => $('.nm', li).textContent)") == ["2026"]                                       # one that is off is never hidden


@pytest.mark.parametrize("size,scale", [((1440, 1100), 1), ((1000, 640), 1), ((960, 540), 2), ((1000, 640), 2)])
def test_nothing_is_cut_at_the_edge(page, size, scale):
    page.resize(*size)
    page.js("document.documentElement.style.setProperty('--t', %s)" % scale)
    try:
        for lang in ("en", "pt"):
            d = of(off={"MASTERS": [1], "JPEG": [0, 3]})
            for x in d["presets"][2]["lines"]:
                x["dry"] = [["MASTERS", YEARS[1]["src"]]]
            show(page, lang, opened=list(FIVE), d=d)
            assert page.js("$$('#td-cards li').filter(li => li.scrollWidth > li.clientWidth + 1 || $('.st', li).getBoundingClientRect().right > $('.ico', li).getBoundingClientRect().left + 1 && $('.ico', li).getBoundingClientRect().top < $('.st', li).getBoundingClientRect().bottom - 1 || "
                           "$('.nm', li).clientWidth < 60 || $('.sw', li).getBoundingClientRect().right > $('.nm', li).getBoundingClientRect().left + 1 && $('.sw', li).getBoundingClientRect().top < $('.st', li).getBoundingClientRect().bottom - 1).map(li => li.textContent)") == []
            assert page.js("$$('.pcard').filter(c => { const r = c.getBoundingClientRect(); return $$('.opener *', c).some(e => e.getBoundingClientRect().right > r.right + 1); }).map(c => c.dataset.card)") == []
            assert page.js("$('#td').scrollWidth <= $('#td').clientWidth"), (lang, size, scale)       # and it does not scroll sideways
            row = {"told": 1, "n": 5, "new": 3, "after": "MASTERS", "past": [{"why": "before", "n": 2, "a": "MASTERS"}]}
            d = of()
            d["quick"] = {"on": False, "phase": "", "news": {}, "error": None, "took": None, "answer": an_answer({"name": "MASTERS", **row}, {"name": "JPEG_MOBILE", **row})}
            show(page, lang, d=d)
            assert page.js("(() => { const r = $('#quick').getBoundingClientRect().right; return $$('#quick .each *').filter(e => e.getBoundingClientRect().right > r - 8 || e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline').map(e => e.textContent); })()") == []
    finally:
        page.js("document.documentElement.style.removeProperty('--t')")
        page.resize(1440, 1100)


# --- no tick, no "all" --------------------------------------------------------------------------------------------

CARDS = {                                            # (the result, what is off now, the main line, a tick?)
    "all on": (result(), [], "Nothing new", True),
    "off since": (result(part=[3, 4], whole=False, total={"todo": 0, "over": 0, "same": 9, "corrupt": 0, "err": 0}), [1], "Nothing new in 3 of 4 folders", False),
    "off at the look": (result("some", 1, part=[3, 4], total={"todo": 0, "over": 0, "same": 9, "corrupt": 0, "err": 0}), [1], "Nothing new in 3 of 4 folders", False),
    "and on again": (result("some", 1, part=[3, 4], total={"todo": 0, "over": 0, "same": 9, "corrupt": 0, "err": 0}), [], "Nothing new in 3 of 4 folders", False),
    "a run": (result("some", 1, part=[3, 4], ran=True), [1], "Up to date in 3 of 4 folders", False),
    "a run, off since": (result(part=[3, 4], ran=True, whole=False), [1], "Up to date in 3 of 4 folders", False),
    "to make": (result("some", 1, part=[3, 4]), [1], "3 to make", False),
    "a line nobody has seen": (result(whole=False, total={"todo": 0, "over": 0, "same": 9, "corrupt": 0, "err": 0}), [], "Nothing new", False),
}


@pytest.mark.parametrize("name", CARDS)
def test_the_tick_of_a_card_needs_every_line(page, name):
    r, off, want, ticked = CARDS[name]
    if name == "all on":
        r = result(total={"todo": 0, "over": 0, "same": 9, "corrupt": 0, "err": 0})
    show(page, off={"MASTERS": off}, results={"MASTERS": r})
    assert text(page, "[data-preset=MASTERS] .count") == want and page.js("[!!$('[data-preset=MASTERS] .tick'), !!$('#td-panel .big .tick')]") == [ticked] * 2


def test_a_card_that_is_off_as_a_whole(page):
    show(page, "pt", every=["MASTERS"], results={"MASTERS": result()})
    assert text(page, "[data-preset=MASTERS] .tells") == "Desligada" and page.js("!$('[data-preset=MASTERS] .tick')")
    assert page.js("$('#look-one').disabled && $('#go-one').disabled && !$('#go-all').disabled")
    show(page, "pt", every=list(FIVE))
    assert page.js("$('#go-all').disabled && $('#look-all').disabled") and "desligadas, em 5 etapas · Ligar todas" in text(page, "#sw-note")


WORDS = ("some", "look", "part", "gaps", "refused", "stopped", "cut", "over", "off", "theirs")


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("word", WORDS)
def test_no_end_says_all_while_a_line_was_off(page, word, lang):
    d = of(off={"MASTERS": [1], "JPEG": list(range(8))}, every=["MOBILE"], now={}, i=4, word=word)
    if word in ("stopped", "cut"):
        d["routine"]["steps"][2]["result"].update(state=word, say=word)
    if word == "theirs":                                                                  # somebody's JXL is in the way of one (whose.py)
        d["routine"]["steps"][2]["result"].update(state=word, say=word, total=None, theirs={"n": 1, "names": ["a.jxl"], "unread": ""})
    show(page, lang, d=d)
    said = page.js("[$('#td-panel').innerText, $('#td-now').innerText, ...$$('.parts li').map(e => e.title)].join('\\n')")
    title = page.js("$('h2.end').textContent")
    assert not re.search(ALL, title, re.I) or word == "off" or "finished" in title or "ficou pronto" in title, title
    left = text(page, "#end-off")
    assert all(x in left for x in ("MASTERS 2025", "MOBILE", "2024", "2027", EVENTS[0][:12])), left
    assert ("and 2 more" if lang == "en" else "e mais 2") in left                        # two of the eight wait in a part that opens
    assert page.js("$$('#end-off li').length") >= 4 and "undefined" not in said and "sw." not in said and "{" not in said
    ticks = page.js("[...$$('#td-panel .steps li'), ...$$('.parts li')].filter(e => $('.tick', e)).map(e => e.textContent.replace('✓', '').slice(0, 11))")
    assert not [x for x in ticks if x.startswith(("MASTERS", "MOBILE")) or x == "JPEG"], ticks
    assert page.js("!$('h2.end .tick')") and "is-good" not in page.js("$('#td-now').className")
    if word == "some":
        assert title == ("Done: 15 of 28 folders." if lang == "en" else "Pronto: 15 de 28 pastas.") or re.search(r"\d+ (of|de) \d+", title), title


def test_good_beside_something_off_has_no_tick(page):
    """His program found nothing while one was off; copies of what was there already."""
    d = of(now={}, i=4, word="some")
    for s, more in zip(d["routine"]["steps"], ({"say": "good", "dry": 1}, {"say": "nothing", "state": "nothing", "off": 1, "of_rows": 9, "total": None}, {}, {}, {})):
        s["result"].update(more)
    show(page, d=d)
    for css in ("#td-panel .steps li", ".parts li"):
        assert page.js("$$('%s').map(e => [!!$('.tick', e), e.className.includes('bad')])" % css) == [[False, False]] * 2 + [[True, False]] * 3


def test_every_word_at_the_end_is_tried():
    """A word more would need its row above."""
    named = set(re.findall(r'return "([a-z]+)"', re.search(r"    def word\(self\):.*?\n    def ", Path(routine.__file__).read_text("utf-8"), re.S)[0])) | {"gaps", "left", "good"}
    assert named - {"good", "left"} == set(WORDS)


@pytest.mark.parametrize("say", ["good", "left", "nothing", "some"])
@pytest.mark.parametrize("gaps", [[], [1]])
def test_the_server_never_calls_it_good_or_left_with_a_line_off(say, gaps):
    r = routine.Routine.__new__(routine.Routine)
    r.over, r.stopping, r.gaps = None, False, gaps
    r.steps = [{"result": {"say": "good"}}, {"result": {"say": say, "off": 1}}]
    assert r.word() == "some"
    r.steps[1]["result"]["off"] = 0
    assert r.word() == ("gaps" if gaps else "left" if say == "left" else "good") or say == "some"
    r.steps[0]["result"]["say"] = "look"
    assert r.word() == "look"


def test_every_sentence_that_says_all_is_known():
    """In both languages: which words of Sync say "all"; none of them is used while a line is off (the tests above)."""
    words = parts.words()
    said = {k for k, w in words.items() if k.startswith(("end.", "today.", "now.", "hist.")) and (re.search(ALL, w["en"], re.I) or re.search(ALL, w["pt"], re.I))}
    assert said == {"end.good", "end.good_one", "end.left", "end.left_one", "end.left_rule", "end.left_rule.one", "end.off", "today.all_off", "hist.seen_all",
                    "end.stopped", "end.stopped_between"}, said                          # (these two: "everything finished is in its place")


def test_while_it_works_what_is_off_is_said(page):
    show(page, "pt", off={"MASTERS": [1], "SRGB": [0, 1]}, now={"MASTERS": [{"s": "work", "kind": "made", "a": 1, "n": 9}, {"s": "off"}, {"s": "wait"}, {"s": "wait"}]}, i=0)
    assert "2 pastas desligadas, em 2 etapas" in page.js("$('#td-now .more').textContent")
    assert page.js("Now.after(Go.r)") == "mais umas 26 pastas depois desta"              # 28 of the bar, without the two of SRGB
    assert [x[2] for x in rows_of(page, "MASTERS")][1] == "Desligada"


# --- the question ----------------------------------------------------------------------------------------------------

def test_the_question_names_what_stays_out(page):
    d = of(off={"MASTERS": [1], "JPEG": list(range(8))}, every=["MOBILE"])
    d["warns"] = [{"off": ["MASTERS", YEARS[1]["src"]], "kind": "dry", "names": ["SRGB"]}]
    show(page, "pt", d=d)
    page.js("Go.early = false; Go.open(Today.s.steps); Go.early = false; Today.render()")
    q = text(page, "#td-panel")
    assert "Desligadas, ficam de fora: MASTERS 2025" in q and "e mais 2" in q and "MOBILE 2024, 2025, 2026, 2027 e o que entrar na lista" in q
    assert "MASTERS 2025 está desligada: em SRGB só entram cópias dos masters que já existem." in q
    assert page.js("$$('#td-panel .steps b').map(b => b.textContent)") == ["MASTERS", "JPEG", "SRGB", "JPEG_MOBILE"]
    page.click("#go-start")
    page.wait("sent.length")
    b = page.js("sent")[0][1]
    assert list(b["steps"]) == list(FIVE) and b["switches"] == {n: "sum of " + n for n in FIVE} and b["sure"] == {}


MOST = {
    "half": ({"n": 1800, "of": 3100}, "MASTERS: 1,800 of the 3,100 JXLs that exist would be replaced by new ones. That is more than half. Yes, replace them.", "MASTERS: 1.800 dos 3.100 JXL que existem seriam trocados por novos. É mais da metade. Sim, pode trocar."),
    "all": ({"n": 9, "of": 9}, "MASTERS: all 9 JXLs that exist would be replaced by new ones. Yes, replace them.", "MASTERS: todos os 9 JXL que existem seriam trocados por novos. Sim, pode trocar."),
    "one": ({"n": 1, "of": 1}, "MASTERS: the only JXL that exists would be replaced by a new one. Yes, replace them.", "MASTERS: o único JXL que existe seria trocado por um novo. Sim, pode trocar."),
    "copies": ({"n": 60, "of": 90, "by": "SRGB"}, "MASTERS: SRGB has made 60 photos again since the count, so about 60 of the 90 JXLs here would be replaced by new ones. Yes, replace them.", "MASTERS: o SRGB refez 60 fotos depois da contagem, então cerca de 60 dos 90 JXL daqui seriam trocados por novos. Sim, pode trocar."),
}


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("how", MOST)
def test_most_would_be_replaced(page, lang, how):
    d = of()
    d["presets"][0]["most"] = MOST[how][0]
    show(page, lang, d=d)
    page.js("Go.open(['MASTERS', 'SRGB']); Go.early = false; Today.render()")
    assert text(page, ".most") == MOST[how][1 + (lang == "pt")]
    assert page.js("$('#go-start').disabled")
    page.click(".most i")
    assert not page.js("$('#go-start').disabled")
    page.js("Today.render()")
    assert page.js("$('[data-sure=MASTERS]').checked && !$('#go-start').disabled")
    page.click("#go-start")
    page.wait("sent.length")
    assert page.js("sent")[0][1]["sure"] == {"MASTERS": MOST[how][0]["n"]}
    show(page, lang, d=d)
    page.js("Go.open(['MASTERS']); Go.early = false; Today.render()")
    assert page.js("$('#go-start').disabled")                                            # asked anew each time


@pytest.mark.parametrize("change", [{"most": {"n": 1709, "of": 1800}}, {"most": {"n": 9, "of": 11}}, {"switches": "another sum"}])
def test_a_yes_is_to_what_was_shown(page, change):
    """A switch beside the open question changes the number: the tick goes with the old one."""
    d = of()
    d["presets"][0]["most"] = {"n": 9, "of": 10}
    show(page, d=d)
    page.js("Go.open(['MASTERS']); Go.early = false; Today.render()")
    page.click(".most i")
    assert not page.js("$('#go-start').disabled")
    old = json.dumps(d)
    d["presets"][0].update(change)
    page.js("Today.set(%s)" % json.dumps(d))
    assert page.js("$('#go-start').disabled && !$('[data-sure=MASTERS]').checked")
    page.js("Today.set(%s)" % old)
    assert page.js("$('[data-sure=MASTERS]').checked")                                   # the very same again: that yes was said


def looked(todo, over, same=9, **k):
    return result(total={"todo": todo, "over": over, "same": same, "corrupt": 0, "err": 0}, **k)


@pytest.mark.parametrize("name,results,line,says", [
    ("some", {"MASTERS": looked(3500, 1700)}, "1.800 novas, 1.700 trocam um JXL que já existe, contado", "1.700 JXLs antigos são trocados por novos, na contagem de {d}. O que foi exportado de novo depois dela também troca o seu JXL. Os originais são apenas lidos."),
    ("one", {"MASTERS": looked(1, 1)}, "1 troca um JXL que já existe, contado", "1 JXL antigo é trocado por um novo, na contagem de {d}. O que foi exportado de novo depois dela também troca o seu JXL. Os originais são apenas lidos."),
    ("none", {"MASTERS": looked(12, 0)}, "12 novas, contado", "Nenhum JXL que já existe é trocado, na contagem de {d}. O que foi exportado de novo depois dela troca o seu JXL. Os originais são apenas lidos."),
    ("run since", {"MASTERS": looked(12, 0, ran=True)}, "o que chegou desde", "JXLs antigos são trocados por novos. Os originais são apenas lidos. Quantos são novos e quantos trocam um antigo, só se sabe depois.")])
def test_the_question_says_how_many_are_replaced(page, name, results, line, says):
    show(page, "pt", results=results)
    page.js("Go.open(['MASTERS'])")
    assert line in text(page, "#td-panel .steps") and says.replace("{d}", page.js(f"when({AT})")) in text(page, "#td-panel")
    assert ("só se sabe depois" in text(page, "#td-panel")) == (name == "run since")


def test_what_an_earlier_step_brings_is_in_no_number(page):
    show(page, "pt", results={"MASTERS": looked(30, 20), "SRGB": looked(4, 4)})
    page.js("Go.open(['MASTERS', 'SRGB'])")
    assert text(page, "#go-replaces") == "Pelo menos 24 JXLs antigos são trocados por novos. Os originais são apenas lidos."
    show(page, "pt", results={"MASTERS": looked(0, 0), "SRGB": looked(4, 4)})            # nothing comes from there
    page.js("Go.open(['MASTERS', 'SRGB'])")
    assert text(page, "#go-replaces").startswith("4 JXLs antigos são")


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_what_the_quick_look_has_seen_is_in_the_sentence_and_in_the_yes(page, lang):
    """All ten were exported again after the count, and the dates say so (the re-check, 1.2)."""
    d = of(results={"MASTERS": looked(0, 0, 10)})
    d["presets"][0].update(most={"n": 10, "of": 10}, swaps={"n": 10, "of": 10, "seen": True})
    show(page, lang, d=d)
    page.js("Go.open(['MASTERS']); Go.early = false; Today.render()")
    assert text(page, "#go-replaces").startswith("At least 10 older" if lang == "en" else "Pelo menos 10 JXLs antigos são trocados") and page.js("$('#go-start').disabled")
    page.click(".most i")
    page.click("#go-start")
    page.wait("sent.length")
    assert page.js("sent")[0][1]["sure"] == {"MASTERS": 10}


# --- where nobody can tell, what is kept, and the way back -----------------------------------------------------------

EV = {"one": ["JPG_only"], "two": ["JPG_only\\1.jpg", "JPG_only\\2.JPG", "JPG_only\\3.jpg"], "three": ["AdobeRGB", "JPG_only\\9.jpg"]}


def events(off=(), fixed=(), was=None, with_=None, states=None, **k):
    """JPEG as a program writes it: a line for each folder or photo, one switch for each event."""
    d = of(**k)
    p, at = d["presets"][1], 0
    rows, some, units = [], [], {}
    for ev, what in EV.items():
        u = f"D:\\2025\\{ev}\\_EXPORT"
        units[u.lower()] = {"src": u, **({"fixed": True} if ev in fixed else {}), **({"was": was[ev]} if ev in (was or {}) else {}), **({"with": with_[ev]} if ev in (with_ or {}) else {})}
        for w in what:
            rows.append({**p["rows"][0], "src": f"{u}\\{w}", "dst": f"{u}\\JXL_jpeg", "marker": "_EXPORT"})
            some.append({"n": len(rows), "key": f"k{at}", "unit": u.lower(), "was": (states or {}).get((ev, at)) or {"s": "none", "at": AT}, **({"off": True} if ev in off else {})})
            at += 1
    p.update(rows=rows, lines=some, units=units, off=len(off), all_off=False, fixed=bool(fixed), first="list.py")
    return d


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_a_programs_list_has_one_switch_for_each_event(page, lang):
    show(page, lang, opened=["JPEG"], d=events(off=["two"]))
    row = lambda: page.js("$$('[data-card=JPEG] .ln > li').map(li => [$('.nm', li).textContent, $('.df', li).textContent, $('.sw', li).getAttribute('aria-checked'), $('.st b', li).textContent])")
    en = lang == "en"
    nothing, off = ("Nothing new", "Off") if en else ("Nada novo", "Desligada")
    assert row() == [["one", "whole folder" if en else "pasta inteira", "true", nothing], ["two", "3 photos" if en else "3 fotos", "false", off], ["three", "1 folder, 1 photo" if en else "1 pasta, 1 foto", "true", nothing]]
    assert page.js("$('[data-open=JPEG]').textContent") == ("3 folders · 1 off" if en else "3 pastas · 1 desligada")
    assert text(page, "#sw-note").startswith("1 folder is off" if en else "1 pasta desligada")
    page.click("[data-card=JPEG] .ln li:nth-child(1) .sw")
    page.click("[data-card=JPEG] .ln li:nth-child(2) .sw")
    assert page.js("sent") == [["lines", {"set": [{"name": "JPEG", "keys": [f"d:\\2025\\{ev}\\_export"], "on": on}]}] for ev, on in (("one", False), ("two", True))]
    page.js("Go.open(['JPEG'])")
    assert "JPEG two" in text(page, "#td-panel .offs")


def test_an_event_says_what_all_its_lines_say(page):
    todo, made = {"s": "todo", "todo": 2, "over": 1, "same": 0, "need": 0, "at": AT}, {"s": "none", "todo": 0, "over": 0, "same": 3, "need": 0, "at": AT}
    show(page, "pt", opened=["JPEG"], d=events(states={("two", 1): todo, ("two", 2): made, ("two", 3): {**todo, "over": 0}, ("three", 4): made, ("three", 5): {"s": "gone"}}))
    said = page.js("$$('[data-card=JPEG] .ln > li .st b').map(x => x.textContent)")
    assert said == ["Nada novo", "3 novas, 1 exportada de novo", "Pasta não encontrada"]
    assert page.js("Lines.sum([{s: 'made', todo: 1}, {s: 'work', a: 0, n: 1}, {s: 'wait'}])") == {"s": "work", "a": 1, "n": 3}
    assert page.js("[Lines.quicks([{s: 'told', new: 1, at: 5}, {s: 'told', new: 2, again: 1, at: 4}]), Lines.quicks([null, {s: 'told', at: 1}]).part, Lines.quicks([null, null]), Lines.quicks([{s: 'told'}, {s: 'gone'}]).s]") == [
        {"s": "told", "at": 4, "n": 0, "new": 3, "again": 1, "dim": 0, "links": 0, "part": False}, True, None, "gone"]


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_an_event_that_got_another_name_says_the_old_one(page, lang, by_steps):
    d = events(off=["one", "two"], was={"one": "D:\\2025\\250101\\_EXPORT"}, with_={"two": "D:\\2025\\three\\_EXPORT"})
    show(page, lang, opened=["JPEG"], d=d)
    was, along = ("it was 250101", "off together with three") if lang == "en" else ("era 250101", "desligada junto com three")
    assert page.js("$$('[data-card=JPEG] .ln > li').slice(0, 2).map(li => [$('.st em', li).textContent, $('.sw', li).title])") == [[was, was], [along, along]]
    assert page.js("Switch.why('JPEG', 'D:\\\\2024\\\\x\\\\_EXPORT', { was: 'D:\\\\2025\\\\x\\\\_EXPORT' })").endswith(" 2025")      # it went to another year
    page.js("Go.open(['JPEG'])")
    assert page.js("$$('#td-panel .offs .why').map(e => e.textContent)") == ["one: " + was, "two: " + along]


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_where_a_list_shows_no_event_there_is_no_switch_and_one_sentence(page, lang, by_steps):
    d = events(fixed=["one", "two", "three"])
    said = "can only be turned off with the whole step" if lang == "en" else "elas só desligam com a etapa inteira"
    show(page, lang, opened=["JPEG"], d=d)
    assert page.js("$$('[data-card=JPEG] .ln .sw').every(b => b.hidden) && !$('[data-card=JPEG] .opener .sw').hidden") and said in text(page, "[data-card=JPEG] .common")
    show(page, lang, opened=["JPEG"], d=events())
    assert said not in text(page, "[data-card=JPEG]")


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_one_that_is_gone_while_another_came_is_named_with_it(page, lang):
    d = events()
    d["presets"][1]["lost"] = [["D:\\2025\\250101\\_EXPORT"], ["D:\\2025\\one\\_EXPORT"]]
    show(page, lang, d=d)
    page.js("Go.open(['JPEG'])")
    assert text(page, "#td-panel .lost") == ("JPEG: the folder 2025\\250101, which is off, is no longer there, and one is new. If it is the same under another name, turn off the new one." if lang == "en" else
                                             "JPEG: a pasta desligada 2025\\250101 não está mais lá, e one é nova. Se é a mesma com outro nome, desligue a nova.")
    d = of(now={}, i=4, word="some")
    d["routine"]["lost"] = [{"name": "MASTERS", "gone": ["D:\\2023", "D:\\2022"], "new": [YEARS[0]["src"]]}]
    d["routine"]["steps"][0]["result"].update(say="good", lost=True, off=0)
    show(page, lang, d=d)
    assert ("the folders 2023 and 2022, which are off, are no longer there, and 2024 is new and ran." if lang == "en" else "as pastas desligadas 2023 e 2022 não estão mais lá, e 2024 é nova e rodou.") in text(page, "#ended .lost")
    assert page.js("$$('#ended .steps li').map(li => !!$('.tick', li))") == [False, True, True, True, True]


def test_what_is_kept_counts_nowhere_and_can_be_switched_on(page):
    d = of()
    d["presets"][0]["kept"] = [{"key": "k1", "src": "D:\\2023"}]
    show(page, "pt", d=d)
    assert text(page, "[data-card=MASTERS] .keep") == "1 desligada não está na lista agora. Ligar" and page.js("!$('#sw-note') && $('.keep span').title === 'D:\\\\2023'")
    assert page.js("$('[data-open=MASTERS]').textContent") == "4 pastas"
    page.click("[data-keep=MASTERS]")
    assert page.js("sent") == [["lines", {"set": [{"name": "MASTERS", "keys": ["k1"], "on": True}]}]]


def test_the_folders_switch_takes_what_is_kept_in_it(page, by_steps):
    d = of(off={"MASTERS": [1]})
    d["presets"][0]["kept"] = [{"key": "k1", "src": "D:\\2025\\ev"}, {"key": "k2", "src": "D:\\20255"}]
    d["presets"][2]["kept"] = [{"key": "k3", "src": "d:\\2025\\ev"}]
    folders(page, d=d)
    page.click("[data-folder=\"D:\\\\2025\"] header .sw")
    page.click("[data-folder=\"D:\\\\2024\"] header .sw")
    a, b = [b["set"] for _, b in page.js("sent")]
    keys = {x["name"]: x["keys"] for x in a}
    assert "k1" in keys["MASTERS"] and "k2" not in keys["MASTERS"] and "k3" in keys["SRGB"] and all(x["on"] for x in a)
    assert not {"k1", "k2", "k3"} & {k for x in b for k in x["keys"]} and not any(x["on"] for x in b)      # to switch off: only what is there


def test_the_way_back(page, by_steps):
    d = of()
    d["switches"]["undo"] = {"what": "all_on", "id": 7}
    show(page, "pt", d=d)
    assert text(page, "#sw-note") == "Todas as pastas estão ligadas · Desfazer"
    page.click("#sw-undo")
    assert page.js("sent") == [["lines", {"do": "undo", "id": 7}]]
    d["switches"]["undo"]["what"] = "go"
    show(page, "pt", d=d)
    page.js("Go.open(['MASTERS'], 7)")
    page.click("#go-not")
    page.wait("!Go.asked")
    assert page.js("sent") == [["lines", {"do": "undo", "id": 7}]]                         # "not now" takes back what was switched on for this question
    show(page, "pt", d=d)
    page.js("Go.open(['MASTERS'], 7)")
    page.click("[data-preset=SRGB]")                                                       # left by a click elsewhere: what is on stays on
    page.js("Go.open(['MASTERS'])")
    page.click("#go-not")
    assert page.js("sent") == [] and page.js("!Go.asked")                                  # and is not for a later question to take back
    folders(page, d=d)
    page.click("[data-folder=\"D:\\\\2025\"] header .link")
    assert page.js("sent")[0][1]["undo"] == "only"


def test_thirty_that_feed_one_step_are_one_sentence(page):
    d = of()
    d["warns"] = [{"off": ["JPEG", r["src"]], "kind": "dry", "names": ["JPEG_MOBILE"]} for r in d["presets"][1]["rows"] * 4]
    show(page, "pt", d=d)
    page.js("Go.open(['JPEG_MOBILE'])")
    notes = page.js("$$('#td-panel .note.mine').map(e => e.textContent)")
    assert len(notes) == 1 and "estão desligadas: em JPEG_MOBILE só entra" in notes[0] and "mais %d" % (len(d["warns"]) - 4) in notes[0]
    d["warns"] = d["warns"][:1]
    show(page, "pt", d=d)
    page.js("Go.open(['JPEG_MOBILE'])")
    assert "está desligada: em JPEG_MOBILE" in text(page, "#td-panel")


def test_what_is_off_stands_above_the_steps(page):
    show(page, off={"MASTERS": [1]})
    page.js("Go.open(Today.s.steps)")
    assert page.js("$('#td-panel .offs').compareDocumentPosition($('#td-panel .steps')) & 4")


def test_every_name_of_what_is_off_can_be_read(page):
    d = of(off={"JPEG": list(range(8))})
    a = an_answer({"name": "JPEG"}, says="none_on", off={"n": 8, "new": 8, "again": 0, "rest": 0, "lines": [["JPEG", x["key"]] for x in d["presets"][1]["lines"][:8]]})
    d["quick"] = {"on": False, "phase": "", "news": {}, "error": None, "took": None, "answer": a}
    show(page, "pt", d=d)
    assert "mais 4" in text(page, "#quick-off > p") and page.js("$$('#quick-off details li').length") == 4 and text(page, "#quick-off summary") == "e mais 4"


def test_a_line_not_looked_at_yet_offers_the_look(page):
    d = of()
    d["presets"][0]["unseen"] = [YEARS[1]["src"]]
    show(page, "pt", d=d)
    assert page.js("$('#look-all').className") == "primary"
    page.js("Go.open(['MASTERS'])")
    assert "MASTERS: ainda não vistas com estes ajustes: 2025. Veja antes o que há de novo." in text(page, "#td-panel") and page.js("!$('#go-start') && !$('#look-first').disabled")


def test_a_file_nobody_can_read_asks_first(page):
    show(page, "pt", problem=True)
    assert "Não deu para ler o que estava desligado" in text(page, "#td-top")
    page.js("Go.open(['MASTERS'])")
    assert page.js("!$('#go-start')")
    page.click("#sw-reset")
    page.wait("sent.length")
    assert page.js("sent") == [["lines", {"do": "reset"}]]


# --- the quick look -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["en", "pt"])
def test_the_dates_of_lines_that_are_off_stand_apart(page, lang):
    d = of(off={"MASTERS": [1]})
    key = d["presets"][0]["lines"][1]["key"]
    a = an_answer({"name": "MASTERS"}, {"name": "SRGB"}, says="none_on", off={"n": 1, "new": 12, "again": 0, "rest": 0, "lines": [["MASTERS", key]]})
    d["quick"] = {"on": False, "phase": "", "news": {}, "error": None, "took": None, "answer": a}
    show(page, lang, d=d)
    assert text(page, "#quick-says") == ("Nothing new by date in the folders that are on" if lang == "en" else "Nada novo pela data nas pastas ligadas")
    assert ("In folders that are off: 12 new (MASTERS 2025)" if lang == "en" else "Em pastas desligadas: 12 novas (MASTERS 2025)") in text(page, "#quick-off") and page.js("!$('#quick-go')")
    on_ = of()
    on_["quick"] = d["quick"]
    on_["switches"]["undo"] = {"what": "go", "id": 9}
    page.js("window.next = %s" % json.dumps(on_))
    page.click("#quick-on")
    page.wait("Go.asked")
    assert page.js("sent") == [["lines", {"set": [{"name": "MASTERS", "keys": [key], "on": True}], "undo": "go"}]] and page.js("[Go.asked, Go.switched]") == [["MASTERS"], 9]          # first on, then the usual question


# --- by folder ---------------------------------------------------------------------------------------------------------

def folders(s, lang="en", d=None, **k):
    show(s, lang, d=d, **k)
    s.js("Folders.on = true; Today.render()")


@pytest.fixture
def by_steps(page):
    yield
    page.js("Folders.on = false; Today.render()")


def test_the_view_is_one_click_and_the_same_lines(page, by_steps):
    show(page, "pt", off={"MASTERS": [1]})
    assert text(page, "#td-ways") == "Etapas Pastas" and page.js("$$('.fcard').length") == 0
    page.click("[data-view=folders]")
    assert page.js("$('#td-cards').hidden") and page.js("$$('.fcard').map(e => [$('h2', e).textContent, $('header .sw', e).getAttribute('aria-checked')])") == [["2024", "true"], ["2025", "mixed"], ["2026", "true"], ["2027", "true"]]
    rows = page.js("$$('.fcard')[1].querySelectorAll('li').values().map(li => [li.dataset.presetRow, $('.sw', li).getAttribute('aria-checked'), $('.st', li).textContent]).toArray()")
    assert rows == [["MASTERS", "false", "Desligada"], ["JPEG", "true", "Nada novo"], ["SRGB", "true", "Nada novo"], ["MOBILE", "true", "Nada novo"], ["JPEG_MOBILE", "true", "Nada novo"]]
    assert text(page, "[data-folder=\"D:\\\\2025\"] [data-preset-row=JPEG] .ds").startswith("5 pastas: ")
    assert page.js("$$('#td-places .tick').length") == 0 and page.js("!!$('#go-all') && !!$('#sw-note')")                # the same button, the same words beside it
    page.click("[data-view=steps]")
    assert page.js("!$('#td-cards').hidden && !$$('.fcard').length")


def test_what_its_switches_send(page, by_steps):
    keys = {n: [lines.key(r) for r in rows] for n, rows in FIVE.items()}
    f25 = "[data-folder=\"D:\\\\2025\"]"
    folders(page, off={"MASTERS": [1]})
    page.click(f25 + " header .sw")                                                       # a dash: all of it on
    page.click(f25 + " [data-preset-row=JPEG] .sw")
    page.click("[data-folder=\"D:\\\\2024\"] header .sw")
    page.click(f25 + " header .link")
    sent = [b["set"] for _, b in page.js("sent")]
    j25, j24 = keys["JPEG"][4:9], keys["JPEG"][:4]
    assert sent[0] == [{"name": n, "keys": k, "on": True} for n, k in (("MASTERS", keys["MASTERS"][1:2]), ("JPEG", j25), ("SRGB", keys["SRGB"][1:2]), ("MOBILE", keys["MOBILE"][1:2]), ("JPEG_MOBILE", keys["JPEG_MOBILE"][4:9]))]
    assert sent[1] == [{"name": "JPEG", "keys": j25, "on": False}]
    assert [x["on"] for x in sent[2]] == [False] * 5 and sent[2][1]["keys"] == j24
    on_ = {(x["name"], k): x["on"] for x in sent[3] for k in x["keys"]}                   # "only this one": every line of every list has its word
    assert set(on_) == {(n, k) for n, ks in keys.items() for k in ks} and {k for (n, k), v in on_.items() if v and n == "JPEG"} == set(j25) and sum(on_.values()) == 13


def test_what_a_folder_says_of_several_lines(page, by_steps):
    n = {"s": "none", "at": AT}
    f25 = "[data-folder=\"D:\\\\2025\"] [data-preset-row=JPEG] .st"
    for some, off, want in (([n] * 5, [], "Nothing new"), ([{"s": "empty"}] * 5, [], "Empty so far"), ([n] * 4 + [{"s": "never"}], [], "Not looked at yet"), ([n] * 5, [4], "1 off, nothing new"), ([n] * 5, [4, 5, 6, 7, 8], "Off"),
                            ([{"s": "todo", "todo": 3, "over": 0}] * 2 + [n] * 3, [4], "1 off, 3 to make"), ([n] * 4 + [{"s": "look", "need": 1, "ran": True}], [], "Something needs a look"), ([n] * 4 + [{"s": "unknown", "at": AT}], [], "Not looked at yet"),
                            ([n] * 4 + [{"s": "none", "after": "MASTERS"}], [], "Counted after MASTERS"), ([n] * 4 + [{"s": "gone"}], [], "Something needs a look"), ([{"s": "made", "ran": True, "todo": 3, "over": 0}] * 5, [], "Gone through")):
        folders(page, d=of(off={"JPEG": off}, was={"JPEG": [n] * 4 + some}))
        assert text(page, f25) == want, some


def test_a_new_line_in_a_folder_that_is_off(page, by_steps):
    d = of(off={"MASTERS": [1], "SRGB": [1], "MOBILE": [1], "JPEG": [4, 5, 6, 7], "JPEG_MOBILE": [4, 5, 6, 7, 8]})
    d["presets"][1]["lines"][8]["new"] = True
    folders(page, "pt", d=d)
    f = "[data-folder=\"D:\\\\2025\"] header"
    assert page.js("$(%s).getAttribute('aria-checked')" % json.dumps(f + " .sw")) == "mixed" and "1 nova, ligada" in text(page, f)


def test_no_such_view_for_one_preset_nor_while_it_works(page, by_steps):
    d = of()
    d["folders"] = []
    folders(page, d=d)
    assert text(page, "#td-ways") == "" and page.js("!$('#td-cards').hidden && !$$('.fcard').length")
    folders(page, now={}, i=1)
    assert text(page, "#td-ways") == "" and page.js("!$('#td-cards').hidden")
    folders(page, can=False)
    assert page.js("$$('.fcard').length") == 4 and page.js("$$('.fcard .sw').length") == 0


@pytest.mark.parametrize("size,scale", [((1440, 1100), 1), ((1000, 640), 1), ((1000, 640), 2)])
def test_nothing_of_a_folder_is_cut(page, by_steps, size, scale):
    page.resize(*size)
    page.js("document.documentElement.style.setProperty('--t', %s)" % scale)
    try:
        for lang in ("en", "pt"):
            d = of(off={"MASTERS": [1], "JPEG": [0, 3]})
            for x in d["presets"][2]["lines"]:
                x["dry"] = [["MASTERS", YEARS[1]["src"]]]
            folders(page, lang, d=d)
            assert page.js("$$('.fcard').filter(c => { const r = c.getBoundingClientRect(); return $$('*', c).some(e => e.getBoundingClientRect().right > r.right + 1); }).map(c => c.dataset.folder)") == []
    finally:
        page.js("document.documentElement.style.removeProperty('--t')")
        page.resize(1440, 1100)


def test_the_words_are_there():
    words, js = parts.words(), "".join(f.read_text("utf-8") for f in paths.WEB_DIR.glob("*.js"))
    py = "".join(f.read_text("utf-8") for f in paths.GUI_DIR.glob("*.py"))
    named = set(re.findall(r'"((?:sw|fo)\.[a-z_]+)"', js + py))
    assert named and not named - set(words) and not {k.replace(".plain", "") for k in words if k.startswith(("sw.", "fo."))} - {x for k in named for x in (k, k + ".one")}


# --- one way of counting folders: an event is one, whatever lines the list has of it ---------------------------------

@pytest.mark.parametrize("lang", ["en", "pt"])
def test_the_folders_that_are_left_are_events(page, lang):
    d = events()
    p = d["presets"][1]                                                                  # six lines, three events
    for x, s in zip(p["lines"], ("through", "work", "wait", "wait", "wait", "wait")):
        x["now"] = {"s": s, "kind": "made", "a": 1, "n": 1}
    r = public(now={}, i=1)["routine"]
    r.update(steps=r["steps"][:2], bar={**r["bar"], "name": "JPEG", "row": 2, "rows": 6})
    d.update(busy=True, routine={**r, "off": [], "came": [], "warns": [], "lost": []})
    show(page, lang, d=d)
    assert page.js("Now.after(Go.r)") == ("1 more folder after this one" if lang == "en" else "mais 1 pasta depois desta")      # and not four
    r.update(i=0, bar={**r["bar"], "name": "MASTERS", "row": 4, "rows": 4})
    for x in p["lines"]:
        x["now"] = {"s": "wait"}
    show(page, lang, d={**d, "routine": {**d["routine"], **r}})
    assert page.js("Now.after(Go.r)") == ("about 3 more folders after this one" if lang == "en" else "mais umas 3 pastas depois desta")


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_the_end_and_history_count_events_too(page, lang):
    """One event of three is off, and it has three of the six lines."""
    d = events(off=["two"])
    run = public(now={}, i=4, word="some")["routine"]
    step = {**run["steps"][1], "result": result("some", 3, 6, ran=True, units=[2, 3])}
    d["routine"] = {**run, "steps": [step], "off": [{"name": "JPEG", "src": ["D:\\2025\\two\\_EXPORT"], "all": False, "n": 3}], "came": [], "warns": [], "lost": []}
    show(page, lang, d=d)
    says = "2 of 3 folders" if lang == "en" else "2 de 3 pastas"
    assert says in text(page, "#ended h2") and says in text(page, "#ended .steps li") and says in page.js("$('#td-now').textContent")
    page.js("window.r = %s" % json.dumps({"kind": "run", "id": "x", "task": "JPEG", "at": AT, "say": "some", **{k: step["result"][k] for k in ("state", "off", "of_rows", "units", "total", "spent")}}))
    assert says in page.js("History.result(r)") and page.js("History.run(r).textContent.includes('%s')" % ("1 folder is off" if lang == "en" else "1 pasta desligada"))


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_two_that_are_new_are_two(page, lang):
    said = page.js("App.lang = '%s'; [[1, 2], [2, 1], [2, 2]].map(([a, b]) => [false, true].map(ran => Switch.lost('JPEG', [['a', 'b'].slice(0, a), ['c', 'd'].slice(0, b)], ran).textContent))" % lang)
    new = [("c and d are new", "c and d are new and ran"), ("c is new", "c is new and ran"), ("c and d are new", "c and d are new and ran")] if lang == "en" else \
        [("c e d são novas", "c e d são novas e rodaram"), ("c é nova", "c é nova e rodou"), ("c e d são novas", "c e d são novas e rodaram")]
    assert all(f"{w}. " in x for row, want in zip(said, new) for x, w in zip(row, want)), said


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_why_there_is_no_switch_is_true(page, lang):
    """A list that has named one event only shows very well which event its lines are of."""
    d = events(fixed=["one", "two", "three"])
    for why, said in (("one", "only one folder so far" if lang == "en" else "só citou uma pasta até agora"), ("some", "does not show which event" if lang == "en" else "não mostra de que evento")):
        d["presets"][1]["fixed"] = why
        show(page, lang, opened=["JPEG"], d=d)
        assert said in text(page, "[data-card=JPEG] .common")
