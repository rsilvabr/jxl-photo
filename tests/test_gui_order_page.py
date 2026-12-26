"""What the page of Sync makes of the order (gui/web/order.js): moving steps, lines
and folders with the pointer and the keyboard, the places that are refused, and
the words of a run that goes folder by folder."""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import lines  # noqa: E402
from test_gui_lines import AT, FIVE  # noqa: E402
from test_gui_switches_page import of, page, show, text  # noqa: E402,F401

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows")
KEYS = [lines.key(r) for r in FIVE["MASTERS"]]


def laid(by_folder=False, hand=False, why="", must=None, places=None, file=True, some=(), **k):
    """What the server says, with the order in it."""
    d = of(**k)
    n = len(d["folders"])
    at = places or list(range(n))
    d["folders"] = [d["folders"][i] for i in at]
    d["order"] = {"steps": {"must": must if must is not None else [["MASTERS", "SRGB", "reads"], ["SRGB", "MOBILE", "reads"], ["JPEG", "JPEG_MOBILE", "reads"], ["MOBILE", "JPEG_MOBILE", "place"]], "hand": hand},
                  "lines": list(some), "folders": {"on": by_folder, "why": why, "must": [], "keys": [lines.norm(f["src"]) for f in d["folders"]], "hand": bool(places)}, "file": file, "mark": "the mark"}
    return d


def drag(s, css, to, behind=False):
    """The grip in one element, held and let go over the upper or lower half of another."""
    x, y = s.js("(() => { const r = $(%s).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()" % json.dumps(css + " .grip"))
    s.down(x, y)
    z = s.js("(() => { const r = $(%s).getBoundingClientRect(); return r.y + r.height * %s; })()" % (json.dumps(to), 0.8 if behind else 0.2))
    s.move(x, (y + z) / 2, held=True)
    s.move(x, z, held=True)
    return x, z


def orders(s):
    return [b for p, b in s.js("sent") if p == "order"]


def step_list(s, **k):
    show(s, k.pop("lang", "en"), d=laid(**k))
    s.js("Order.moving = true; Folders.on = false; Today.render()")


@pytest.fixture(autouse=True)
def tidy(page):                                                                          # noqa: F811
    yield
    page.js("Order.moving = false; Folders.on = false; $('#toast').hidden = true; delete Order.held; Order.held = null")


# --- steps

def test_the_way_in_and_out(page):                                                       # noqa: F811
    show(page, d=laid())
    assert text(page, "#or-steps") == "Change the order" and not page.js("!!$('#or-list')")
    page.click("#or-steps")
    assert page.js("$$('.turns [data-mv]').map(e => e.dataset.mv)") == list(FIVE) and page.js("$('#td-cards').hidden")
    assert "MOBILE comes after SRGB: it uses what SRGB makes." in text(page, "#or-list") and "jpeg_sem_tiff.py" in text(page, "#or-list")
    page.click("#or-ready")
    assert not page.js("!!$('#or-list')") and not page.js("$('#td-cards').hidden") and orders(page) == []


def test_nothing_that_could_be_moved_shows_nothing(page):                                # noqa: F811
    names = list(FIVE)
    show(page, d=laid(must=[[a, b, "reads"] for i, a in enumerate(names) for b in names[i + 1:]]))
    assert not page.js("!!$('#or-steps')")
    show(page, d=laid(now={}))                                                           # nor while a run goes on
    assert not page.js("!!$('#or-steps') || $$('.ln.moves').length")


def test_a_step_is_dragged(page):                                                        # noqa: F811
    step_list(page)
    x, y = drag(page, "[data-mv=JPEG]", "[data-mv=MASTERS]")
    assert page.js("$('[data-mv=MASTERS]').dataset.drop") == "before" and page.js("!$('#or-tip') || $('#or-tip').hidden")
    page.up(x, y)
    page.wait("sent.length")
    assert orders(page) == [{"of": "steps", "order": ["JPEG", "MASTERS", "SRGB", "MOBILE", "JPEG_MOBILE"]}]
    assert not page.js("!!$('[data-drop], [data-held]')")


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_a_place_that_is_not_allowed_takes_nothing_and_says_why(page, lang):             # noqa: F811
    step_list(page, lang=lang)
    x, y = drag(page, "[data-mv=SRGB]", "[data-mv=MASTERS]")
    assert page.js("$('[data-mv=MASTERS]').dataset.drop") == "before no"
    says = "SRGB comes after MASTERS: it uses what MASTERS makes." if lang == "en" else "SRGB vem depois de MASTERS: usa o que MASTERS faz."
    assert text(page, "#or-tip") == says
    page.up(x, y)
    page.wait("!$('#toast').hidden")
    assert text(page, "#toast p") == says and orders(page) == [] and page.js("$('#or-tip').hidden")


def test_let_go_with_escape(page):                                                       # noqa: F811
    step_list(page)
    x, y = drag(page, "[data-mv=JPEG]", "[data-mv=MASTERS]")
    page.key("Escape", code=27)
    page.up(x, y)
    assert orders(page) == [] and page.js("Order.held === null") and page.js("!!$('#or-list')")


def test_what_comes_while_something_is_held_waits(page):                                 # noqa: F811
    step_list(page)
    x, y = drag(page, "[data-mv=JPEG]", "[data-mv=MASTERS]")
    page.js("window.li = $('[data-mv=JPEG]'); Today.set(%s)" % json.dumps(laid(hand=True)))
    assert page.js("li.isConnected && Order.late")
    page.up(x, y)
    page.wait("sent.length")
    assert page.js("!li.isConnected && !Order.late") and len(orders(page)) == 1


def test_the_arrows_and_the_keyboard(page):                                              # noqa: F811
    step_list(page)
    assert page.js("$('[data-mv=MASTERS] .up').disabled && $('[data-mv=JPEG_MOBILE] .down').disabled")
    page.click("[data-mv=JPEG] .up")
    page.wait("sent.length")
    page.js("$('[data-mv=JPEG] .grip').focus()")
    page.cdp("Input.dispatchKeyEvent", type="keyDown", key="ArrowUp", windowsVirtualKeyCode=38, modifiers=1)
    page.wait("sent.length > 1")
    assert [o["order"][0] for o in orders(page)] == ["JPEG", "JPEG"]
    page.wait("$('#or-live')?.textContent")
    assert text(page, "#or-live") == "JPEG, 1 of 5"
    page.js("$('[data-mv=SRGB] .grip').focus()")
    page.cdp("Input.dispatchKeyEvent", type="keyDown", key="ArrowDown", windowsVirtualKeyCode=40, modifiers=1)
    page.wait("!$('#toast').hidden")
    assert len(orders(page)) == 2 and "MOBILE comes after SRGB" in text(page, "#toast p")


@pytest.mark.parametrize("file,key", [(True, "Back to the order of the steps file"), (False, "Back to the usual order")])
def test_the_way_back(page, file, key):                                                  # noqa: F811
    show(page, d=laid(hand=True, file=file))
    assert text(page, "[data-back=steps]") == key
    page.click("[data-back=steps]")
    page.wait("sent.length")
    assert orders(page) == [{"of": "steps"}]


def test_locked_while_anything_is_at_it(page):                                           # noqa: F811
    d = laid()
    d["other"] = {"dry": False, "now": None, "steps": [], "stopping": False}
    show(page, opened=["MASTERS"], d=d)
    page.js("Order.moving = true; Today.render()")
    assert page.js("$$('.grip').length > 5 && $$('.grip, .turns .ico').every(b => b.disabled)")


# --- lines

def test_a_line_is_dragged_in_its_card(page):                                            # noqa: F811
    show(page, opened=["MASTERS"], d=laid())
    x, y = drag(page, "[data-card=MASTERS] .ln li:nth-child(3)", "[data-card=MASTERS] .ln li:nth-child(1)")
    page.up(x, y)
    page.wait("sent.length")
    assert orders(page) == [{"of": "lines", "name": "MASTERS", "order": [KEYS[2], KEYS[0], KEYS[1], KEYS[3]]}]
    page.js("$('[data-card=MASTERS] .ln li:nth-child(1) .sw').focus()")
    page.cdp("Input.dispatchKeyEvent", type="keyDown", key="ArrowDown", windowsVirtualKeyCode=40, modifiers=1)
    page.wait("sent.length > 1")
    assert orders(page)[1]["order"] == [KEYS[1], KEYS[0], KEYS[2], KEYS[3]]


def test_the_lines_stand_as_they_run(page):                                              # noqa: F811
    d = laid(some=["MASTERS"], was={"MASTERS": [{"s": "never"}, {"s": "none", "at": AT}, {"s": "none", "at": AT}, {"s": "gone"}]})
    p = d["presets"][0]
    p["lines"] = [p["lines"][i] for i in (3, 0, 2, 1)]
    show(page, "pt", opened=["MASTERS"], d=d)
    assert page.js("$$('[data-card=MASTERS] .ln .nm').map(e => e.textContent)") == ["2027", "2024", "2026", "2025"]
    assert text(page, "[data-card=MASTERS] .ln li:nth-child(1) .st").startswith("Pasta não encontrada")
    page.click("[data-back=MASTERS]")
    page.wait("sent.length")
    assert orders(page) == [{"of": "lines", "name": "MASTERS"}]
    show(page, "pt", opened=["MASTERS"], d=laid())
    assert not page.js("!!$('[data-back=MASTERS]')")


def test_a_list_of_an_older_jxl_photo_has_no_grips(page):                                # noqa: F811
    show(page, opened=["MASTERS"], d=laid(can=False))
    assert not page.js("!!$('.ln.moves')") and page.js("getComputedStyle($('.ln .grip')).display") == "none"


# --- folders

def test_folder_by_folder_is_chosen_and_said(page):                                      # noqa: F811
    show(page, d=laid())
    page.js("Folders.view(true)")
    assert not page.js("!!$('.fcard .grip')")
    page.click("[data-by=folder]")
    page.wait("sent.length")
    assert orders(page) == [{"of": "by_folder", "on": True}]
    show(page, d=laid(by_folder=True))
    page.js("Folders.view(true)")
    names = page.js("$$('.fcard h2').map(e => e.textContent)")
    assert names[:2] == ["2024", "2025"] and "All steps of 2024 first, then all steps of 2025" in text(page, "#td-ways")
    assert text(page, "#or-note") == "Folder by folder: 2024, then 2025, then 2026, then 2027"
    x, y = drag(page, "[data-folder$='2026']", "[data-folder$='2024']")
    page.up(x, y)
    page.wait("sent.length")
    assert [k[-4:] for k in orders(page)[0]["order"]] == ["2026", "2024", "2025", "2027"]


def test_why_it_cannot_go_by_folder(page):                                               # noqa: F811
    for why, says in (("or.ring", "only go step by step"), ("sw.old", "can't run single folders")):
        show(page, d=laid(why=why))
        page.js("Folders.view(true)")
        assert page.js("$('[data-by=folder]').disabled") and says in text(page, "#td-ways")


def test_the_question_names_the_folders_and_sends_what_was_shown(page):                  # noqa: F811
    show(page, "pt", d=laid(by_folder=True, places=[2, 1, 0, 3], off={"MASTERS": [3], "SRGB": [3], "MOBILE": [3]}))
    page.js("Go.open(Today.s.steps)")
    assert text(page, "#go-tour") == "Pasta por pasta: 2026, depois 2025, depois 2024"
    page.wait("!$('#go-start').disabled")
    page.click("#go-start")
    page.wait("sent.length")
    assert page.js("sent")[0][1]["order"] == "the mark"
    show(page, "pt", d=laid(by_folder=True))
    page.js("Go.open(['MASTERS'])")
    assert not page.js("!!$('#go-tour')")                                                # one step: a plain run


def tour(i=1, done=()):
    names = ("2026", "2025", "2024", "2027")
    return {"i": i, "waits": 7, "folders": [{"src": "D:\\" + n, "name": n, "state": "done" if k < i else "at" if k == i else "wait", "todo": 45 if k < i else 0, "need": 0, "good": True, "off": [], "held": [], "x": 1 if k < i else 0.4 if k == i else 0} for k, n in enumerate(names)]}


@pytest.mark.parametrize("lang,says", [("en", "folder 2 of 4 · SRGB, step 3 of 5"), ("pt", "pasta 2 de 4 · SRGB, etapa 3 de 5")])
def test_while_it_works(page, lang, says):                                               # noqa: F811
    d = laid(by_folder=True, now={"SRGB": [{"s": "made", "todo": 3, "ran": True}, {"s": "work", "kind": "made", "a": 3, "n": 9}, {"s": "wait"}, {"s": "wait"}]}, i=2)
    d["routine"]["tour"], d["routine"]["far"] = tour(), 4
    for s in d["routine"]["steps"]:
        s["result"] = None
    show(page, lang, d=d)
    assert text(page, "#td-now .step b") == "2025" and text(page, "#td-now .step span") == says
    assert page.js("$$('#td-now .parts li').map(e => [e.textContent.replace('\u2713', ''), e.className])") == [["2026", "good"], ["2025", "at"], ["2024", "wait"], ["2027", "wait"]]
    assert "45" in text(page, "#run-tour") and "2026" in text(page, "#run-tour")
    waits = "Waiting" if lang == "en" else "Esperando"
    assert waits in text(page, "[data-card=SRGB] .ln li:nth-child(3)") and "Off" not in text(page, "[data-card=SRGB]") and "Desligada" not in text(page, "[data-card=SRGB]")
    assert page.js("$('[data-open=JPEG_MOBILE]').getAttribute('aria-expanded')") == "true"          # begun in an earlier folder: it stays open


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_a_folder_says_what_of_it_was_not_done(page, lang):                              # noqa: F811
    d = laid(by_folder=True, now={}, i=2)
    d["routine"]["tour"] = tour(3)
    d["routine"]["tour"]["folders"][0].update(good=False, off=["SRGB"])
    d["routine"]["tour"]["folders"][1].update(good=False, held=["JPEG"], todo=0)
    for s in d["routine"]["steps"]:
        s["result"] = None
    show(page, lang, d=d)
    says = {"en": ("SRGB off", "JPEG not done", "all steps done"), "pt": ("SRGB com algo desligado", "JPEG por fazer", "todas as etapas feitas")}[lang]
    li = page.js("$$('#td-now .parts li').map(e => [e.className, !!$('.tick', e), e.title])")
    assert li[0] == ["left", False, "2026: " + says[0]] and li[1] == ["bad", False, "2025: " + says[1]] and li[2][:2] == ["good", True]
    told = [x.lower() for x in page.js("$$('#run-tour li').map(e => e.textContent)")]
    assert says[0].lower() in told[0] and says[2] not in told[0] and says[1].lower() in told[1] and says[2] not in told[1] and says[2] in told[2]
    d["routine"]["others"] = ["MOBILE"]                                                  # a run of some steps: not "all steps"
    show(page, lang, d=d)
    assert says[2] not in page.js("$('#run-tour').textContent.toLowerCase()")


ECHO = "post = async (p, b = {}) => { sent.push([p, b]); return window.next || Today.s; }"


def alt(page, key, code):                                                                # noqa: F811
    page.cdp("Input.dispatchKeyEvent", type="keyDown", key=key, windowsVirtualKeyCode=code, modifiers=1)


def test_quick_moves_go_on_from_each_other(page):                                        # noqa: F811
    step_list(page, must=[])
    page.js("post = async (p, b = {}) => { sent.push([p, b]); await new Promise(ok => setTimeout(ok, 400)); return window.next || Today.s; }; $('[data-mv=MASTERS] .grip').focus()")
    try:
        for _ in range(3):
            alt(page, "ArrowDown", 40)
        page.wait("sent.length > 1 && !Order.next.size")
        assert [o["order"].index("MASTERS") for o in orders(page)] == [1, 3]              # the first at once, the other two together
        alt(page, "End", 35)
        page.wait("sent.length > 2 && !Order.next.size")
        assert orders(page)[-1]["order"][-1] == "MASTERS"
    finally:
        page.js(ECHO)


def test_what_the_server_refuses_is_not_told_as_done(page):                              # noqa: F811
    step_list(page)
    page.js("Order.say(''); post = async () => { throw Object.assign(new Error('x'), { key: 'or.gone' }); }; $('[data-mv=JPEG] .grip').focus()")
    try:
        alt(page, "ArrowUp", 38)
        page.wait("!$('#toast').hidden && !Order.next.size")
        assert text(page, "#or-live") == "" and "nothing was moved" in text(page, "#toast p")
    finally:
        page.js(ECHO)


def test_no_word_of_the_panel_is_broken(page):                                           # noqa: F811
    page.resize(1200, 860)
    try:
        show(page, "pt", d=laid())
        page.js("Today.pick = 'MASTERS'; Today.render()")
        assert page.js("$$('#td-panel .recipe dd').at(-1).textContent") == "desligada"
        assert page.js("(() => { const e = $$('#td-panel .recipe dd').at(-1), r = document.createRange(); r.selectNodeContents(e); return r.getClientRects().length; })()") == 1
    finally:
        page.resize(1440, 1100)


@pytest.mark.parametrize("size,scale", [((1200, 860), 1), ((1000, 640), 1), ((1000, 640), 2)])
def test_nothing_is_cut_at_the_edge(page, size, scale):                                  # noqa: F811
    page.resize(*size)
    page.js("document.documentElement.style.setProperty('--t', %s)" % scale)
    try:
        for lang in ("en", "pt"):
            for view in ("Order.moving = true; Folders.on = false", "Order.moving = false; Folders.on = true", "Order.moving = false; Folders.on = false"):
                show(page, lang, opened=["MASTERS", "JPEG"], d=laid(by_folder=True, hand=True, some=["MASTERS"]))
                page.js(view + "; Today.render()")
                assert page.js("(() => { const b = $('#td'), r = b.getBoundingClientRect(); return [...b.querySelectorAll('.grip, .sw, .ico, .turn *, .turns *')].filter(e => e.offsetParent && !e.hidden).map(e => [e.className, e.getBoundingClientRect()]).filter(([, q]) => q.width && (q.right > r.right + 1 || q.left < r.left - 1)).length + (b.scrollWidth > b.clientWidth + 1 ? 1000 : 0); })()") == 0, (lang, view)
                assert page.js("$$('.ln.moves li').every(li => { const a = $('.grip', li).getBoundingClientRect(), s = $('.sw', li).getBoundingClientRect(); return !s.width || a.right <= s.left + 1 || a.bottom <= s.top + 1 || a.top >= s.bottom - 1; })"), (lang, view)
    finally:
        page.resize(1440, 1100)
        page.js("document.documentElement.style.removeProperty('--t')")
