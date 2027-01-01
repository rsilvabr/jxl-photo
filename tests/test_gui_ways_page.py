"""The ways in the page of Convert (gui/web/ways.js): what somebody sees who never heard
of a mode, the open list with its joined switches, the panel that follows the choice, the
pointer and the keyboard, and the words at the end."""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import paths, shell  # noqa: E402
from gui.dev import drive  # noqa: E402

pytestmark = pytest.mark.skipif(not shell.EdgeShell.find_browser(), reason="needs Edge")
needs = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool"))), reason="needs the tools")
LANGS = pytest.mark.parametrize("lang", ["en", "pt"])
TREE = {"Beach/_EXPORT/TIFF16": 6, "Beach/_EXPORT/Print": 2, "Town": 4}


def library(folder):
    from PIL import Image
    n = 0
    for d, many in TREE.items():
        (folder / d).mkdir(parents=True)
        for _ in range(many):
            n += 1
            tifffile.imwrite(folder / d / f"p{n:02}.tif", np.random.default_rng(n).integers(0, 65535, (40, 60, 3), np.uint16), photometric="rgb", software="Capture One")
    (folder / "Phone").mkdir()
    Image.fromarray(np.zeros((40, 60, 3), np.uint8)).save(folder / "Phone" / "j.jpg")
    return folder


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    d = tmp_path_factory.mktemp("page")
    with drive.Session([library(d / "Trip")], data=d / "data", size=(1200, 860), env={"JXLPHOTO_SETTINGS": ""}) as s:
        s.wait("App.photos?.done")
        s.js("App.state.settings.hinted = true; window.realPost = post; window.asked = []")
        yield s
        assert not [x for x in s.log if "409" not in x and "status of 400" not in x], s.log      # (a way that a kind of work can't do is refused)


def ready(s, more="true"):
    s.wait(f"Convert.plan && !Convert.waiting && Ways.info && ({more})", 60)


def fresh(s, lang="en", kinds=("tiff",)):
    s.js(f"language('{lang}'); App.kinds = new Set({json.dumps(list(kinds))}); go('photos'); Ways.reset(); Convert.touched = false; Convert.task = 'masters'; Convert.plan = null; Convert.showSetup = true; go('convert')")
    ready(s)


def panel(s):
    return s.js("$('#cv-panel').innerText").replace("\u00a0", " ")


def way(s):
    return s.js("Ways.way && [Ways.way.n, Ways.way.sub]")


COPY = {"en": "Above 0.3 this is a copy, not a master: keep the TIFFs. Free up space does not take them.", "pt": "Acima de 0,3 isto é uma cópia, não um master: guarde os TIFFs. O Liberar espaço não mexe neles."}


@LANGS
def test_above_the_masters_it_is_a_copy_and_said_before_the_press(page, lang):
    fresh(page, lang, ("tiff", "jpeg"))
    note = "$('#cv-copy')?.textContent ?? null"
    try:
        for d, small in ((0.1, {"en": "Good for an archive.", "pt": "Boa para guardar como master."}[lang]), (0, {"en": "Every pixel comes back", "pt": "Cada pixel volta"}[lang])):
            page.js(f"Convert.set('d', {d})")
            assert page.js(note) is None and small in page.js("$('#cv .lines').innerText")
        for d in (0.11, 0.2, 0.3):                                          # a master, but Free up space takes no TIFF for it
            page.js(f"Convert.set('d', {d})")
            assert page.js(note) is None and {"en": "Keep the TIFFs: Free up space takes them only up to 0.1.", "pt": "Guarde os TIFFs: o Liberar espaço só os pega até 0,1."}[lang] in page.js("$('#cv .lines').innerText"), d
        for d in (0.31, 1, 2, 5):
            page.js(f"Convert.set('d', {d})")
            assert page.js(note) == COPY[lang] and page.js("$('#cv .lines').innerText").count(COPY[lang]) == 1, d
            assert page.js("getComputedStyle($('#cv-copy')).fontSize") != page.js("getComputedStyle($('#cv .lines small')).fontSize")      # no small grey line
        for w, h in ((1440, 900), (1000, 640)):
            page.resize(w, h)
            assert page.js("(() => { $('#cv').scrollTop = 0; const r = $('#cv-copy').getBoundingClientRect(), g = $('#cv-go').getBoundingClientRect(); return r.top > 0 && r.bottom < innerHeight && g.bottom <= innerHeight; })()"), (w, h)
        page.js("Convert.task = 'srgb'; Convert.touched = true; Convert.opts.srgb.format = 'jxl'; Convert.opts.srgb.d = 1; Convert.render()")
        assert page.js(note) is None
        # Scans that stay without loss are masters at every distance.
        page.js("window.treats = App.photos.items.map(i => [i, i.treat, i.scan_d]); for (const i of App.photos.items) if (i.kind === 'tiff') { i.treat = 'scan'; i.scan_d = 0; } Convert.task = 'masters'; Convert.set('d', 1)")
        assert page.js(note) is None
        page.js("treats.find(x => x[0].kind === 'tiff')[0].treat = ''; Convert.render()")
        assert page.js(note) == COPY[lang]
    finally:
        page.resize(1200, 860)
        page.js("for (const [i, a, b] of window.treats || []) { i.treat = a; i.scan_d = b; } Convert.opts.masters.d = 0.1; Convert.typing = false; language('en')")


# --- somebody new ---------------------------------------------------------------------------------------

@LANGS
def test_the_list_stays_closed_and_one_line_proposes(page, lang):
    fresh(page, lang)
    text = page.js("$('#cv-where').innerText")
    assert "Trip - JXL masters" in text and ("Other ways (modes 0 to 8)" if lang == "en" else "Outros jeitos (modos 0 a 8)") in text
    assert ("8 of the 12 photos are in _EXPORT folders. Put the new files in there? The other 4 are not taken." if lang == "en" else
            "8 das 12 fotos estão em pastas _EXPORT. Quer os arquivos novos lá dentro? As outras 4 não entram.") in text
    assert page.js("$$('#cv-where .goes').length") == 0 and "12" in panel(page) and ("What will happen" if lang == "en" else "O que vai acontecer") in panel(page)
    page.js("$('#way-hint').click()")                                  # it only moves the choice
    page.wait("Convert.plan?.way && !Convert.waiting")
    assert way(page) == [6, ""] and page.js("!Convert.run") and page.js("$('#way-hint')") is None
    assert ("8 of 12 photos" if lang == "en" else "8 das 12 fotos") in panel(page).replace("\n", " ")
    assert ("4 are left out: not in a folder _EXPORT." if lang == "en" else "4 ficam de fora: não estão em pastas _EXPORT.") in panel(page)
    assert page.js("$('#cv-go').textContent") == ("Convert 8 photos" if lang == "en" else "Converter 8 fotos")
    assert page.js("$('#way-said').textContent") == ("Inside the export folders, from all6" if lang == "en" else "Dentro das pastas de exportação, de todas6")
    page.js("$('#left-which').click()")
    assert page.js("$$('#cv-panel .names:not(#cv-doubt) li b').map(b => b.textContent)") == [f"p{n:02}.tif" for n in range(9, 13)]


@LANGS
def test_the_open_list(page, lang):
    fresh(page, lang)
    page.js("$('#ways-open').click()")
    en = lang == "en"
    assert page.js("$$('.way b').map(b => b.firstChild.textContent)") == (
        ["A new folder beside", "Next to each photo", "In a subfolder, with the photos", "In a folder beside each folder", "All in one folder", "Inside the export folders"] if en else
        ["Uma pasta nova ao lado", "Ao lado de cada foto", "Numa subpasta, junto das fotos", "Numa pasta ao lado de cada pasta", "Todas numa pasta só", "Dentro das pastas de exportação"])
    assert page.js("$$('.switch button').map(b => [b.dataset.mode, b.innerText.replace(/\\s+/g, ' ').trim()])") == [[m, f"{w} {m}"] for m, w in (
        (("8", "with subfolders"), ("0", "this folder only"), ("3", "in each folder"), ("1", "this folder only"), ("5", "fixed name: JXL_16bits"), ("4", "renamed: TIFF becomes JXL"), ("6", "from all"), ("7", "from one only")) if en else
        (("8", "com subpastas"), ("0", "só esta pasta"), ("3", "em cada pasta"), ("1", "só esta pasta"), ("5", "nome fixo: JXL_16bits"), ("4", "nome trocado: TIFF vira JXL"), ("6", "de todas"), ("7", "de uma só")))]
    # Pressing a line takes its first half; pressing a half takes the line too. No folder list before 7 is on.
    for line, first in (("beside", 8), ("sub", 3), ("sibling", 5), ("export", 6)):
        page.js(f"$('[data-line={line}]').click()")
        ready(page, f"Convert.plan.way?.n === {first}")
        assert page.js("$$('.way .to').filter(b => b.ariaChecked === 'true').map(b => b.dataset.line)") == [line] and page.js("$('#way-sub')") is None
        assert page.js("$$('.switch .on').map(b => b.dataset.mode)") == [str(first)]
    page.js("$('[data-mode=\"7\"]').click()")
    ready(page, "Convert.plan.way?.n === 7")
    assert way(page) == [7, "TIFF16"] and page.js("$$('#way-sub option').map(o => o.textContent)") == (["TIFF16 (6 photos)", "Print (2 photos)"] if en else ["TIFF16 (6 fotos)", "Print (2 fotos)"])
    assert ("6 are left out: not in _EXPORT\\TIFF16." if en else "6 ficam de fora: não estão em _EXPORT\\TIFF16.") in panel(page)
    assert page.js("$$('.tree p').map(p => p.innerText.replace(/\\s+/g, ' ').trim())") == (
        ["Trip\\", "└ Beach\\_EXPORT\\", "├ TIFF16\\ 6 photos", "└ 16B_JXL\\ 6 new"] if en else ["Trip\\", "└ Beach\\_EXPORT\\", "├ TIFF16\\ 6 fotos", "└ 16B_JXL\\ 6 novas"])
    page.js("$('#way-sub').value = 'Print'; $('#way-sub').dispatchEvent(new Event('change'))")
    ready(page, "Convert.plan.way?.sub === 'Print'")
    assert page.js("Convert.plan.todo") == 2
    page.js("$('#ways-close').click()")
    assert page.js("$('.goes')") is None and page.js("$('#way-said').textContent").startswith("Inside the export folders, only Print" if en else "Dentro das pastas de exportação, só Print")
    assert page.js("document.activeElement.id") == "ways-open"


def test_the_choice_begins_anew(page):
    """For other photos the new folder beside is chosen again; for a kind of work that a way can't do, too."""
    fresh(page)
    page.js("Ways.pick(4)")
    ready(page, "Convert.plan.way?.n === 4")
    page.js("emit('collection', App.photos)")
    assert way(page) is None and page.js("Ways.open") is False
    fresh(page)
    page.js("Ways.pick(8)")
    ready(page, "Convert.plan.way?.n === 8")
    page.js("$('[data-task=phone]').click()")
    ready(page, "Convert.plan.task === 'phone'")
    assert way(page) is None and "Smaller copies" in panel(page)
    page.js("$('#toast').hidden = true")


def test_a_way_that_is_not_offered_says_why(page):
    fresh(page)
    page.js("$('[data-task=phone]').click(); Ways.open = true")
    ready(page, "Convert.plan.task === 'phone' && Ways.info.task === 'phone'")
    page.js("Convert.where()")
    off = page.js("$$('.way.off').map(w => [$('.to', w).dataset.line, $('.to', w).disabled, $('.c', w).textContent, $('.to', w).ariaLabel])")
    assert [x[:2] for x in off] == [["beside", True]] and "name of its master" in off[0][2] and "name of its master" in off[0][3]
    page.js("Ways.open = false; $('[data-task=masters]').click()")


# --- the pointer and the keyboard ---------------------------------------------------------------------------

def test_the_panel_follows_the_pointer_and_the_choice_stays(page):
    fresh(page)
    page.js("$('#ways-open').click(); $('[data-mode=\"7\"]').click()")
    ready(page, "Convert.plan.way?.n === 7")
    page.js("$('[data-mode=\"3\"]').dispatchEvent(new PointerEvent('pointerenter'))")
    page.wait("$('#cv-panel h2').textContent === 'What would happen'", 10)
    text = panel(page)
    assert "JXL_16bits" in text and "12" in text and page.js("$('#cv-go').textContent") == "Convert 6 photos" and way(page) == [7, "TIFF16"]
    page.js("$('.goes').dispatchEvent(new PointerEvent('pointerleave'))")
    assert page.js("$('#cv-panel h2').textContent") == "What will happen" and "16B_JXL" in panel(page)
    page.js("$('[data-mode=\"3\"]').dispatchEvent(new PointerEvent('pointerenter')); $('.goes').dispatchEvent(new PointerEvent('pointerleave'))")      # only passing by
    page.js("new Promise(ok => setTimeout(ok, 700))")
    assert page.js("$('#cv-panel h2').textContent") == "What will happen"


def at(s, css):
    return s.js(f"(() => {{ const e = $({json.dumps(css)}); e.scrollIntoView({{ block: 'nearest' }}); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()")


def glide(s, to, step=18):
    """The pointer as a hand moves it: in small steps, from where it was."""
    a = getattr(s, "hand", (5, 850))
    n = max(1, int(max(abs(to[0] - a[0]), abs(to[1] - a[1])) / step))
    for i in range(1, n + 1):
        s.move(a[0] + (to[0] - a[0]) * i / n, a[1] + (to[1] - a[1]) * i / n)
        time.sleep(0.005)
    s.hand = to


def press(s, css, held=0.08):
    glide(s, at(s, css))
    s.down(*s.hand)
    time.sleep(held)
    s.up(*s.hand)


@pytest.fixture
def held(page):
    """What the page asks is counted, and a run never begins."""
    fresh(page)
    page.js("""window.said = []; window.post = (u, b) => { said.push([u, b?.way?.n ?? null]); return u === 'run' ? Promise.reject(Object.assign(new Error('held'), { key: 'err.internal' })) : realPost(u, b); }; $('#ways-open').click()""")
    yield page
    page.js("window.post = realPost; $('#toast').hidden = true; Ways.reset(); document.activeElement.blur()")
    page.move(5, 850)
    page.hand = (5, 850)


TITLE = "$('#cv-panel h2').textContent"


@pytest.mark.parametrize("hold", [0.06, 0.1, 0.14])
def test_no_press_on_the_list_is_lost(held, hold):
    """The pointer rested there, so the panel shows that way already; the button is held as long as people hold it."""
    for n in (3, 5, 8, 6, 4, 1):
        glide(held, at(held, f'[data-mode="{n}"]'))
        time.sleep(0.35)
        press(held, f'[data-mode="{n}"]', hold)
        held.wait(f"Ways.way?.n === {n}", 3)
    held.wait("!Convert.waiting")


def test_the_list_is_the_same_while_the_pointer_rests_on_it(held):
    press(held, '[data-mode="7"]')
    held.wait("Convert.plan.way?.n === 7 && !Convert.waiting")
    held.js("said.length = 0; window.were = $$('.goes *'); document.activeElement.blur()")
    glide(held, at(held, '[data-mode="3"]'))
    held.wait(TITLE + " === 'What would happen'", 10)
    time.sleep(1)
    assert held.js("said") == [["plan", 3]] and held.js("$$('.goes *').every((e, n) => e === were[n]) && were.length === $$('.goes *').length")
    held.js("$('[data-mode=\"3\"]').focus()")                         # the focus on it asks nothing more than once either
    time.sleep(0.6)
    assert len(held.js("said")) <= 2 and held.js("document.activeElement.dataset.mode") == "3"


@pytest.mark.parametrize("chosen,looked", [(8, 3), (3, 5), (5, 1), (6, 8)])
def test_what_the_button_does_is_what_the_panel_says(held, chosen, looked):
    press(held, f'[data-mode="{chosen}"]')
    held.wait(f"Convert.plan.way?.n === {chosen} && !Convert.waiting")
    mine = panel(held)
    glide(held, at(held, f'[data-mode="{looked}"]'))
    held.wait(TITLE + " === 'What would happen'", 10)
    assert panel(held) != mine
    glide(held, at(held, "#cv-go"))
    assert held.js(TITLE) == "What will happen" and panel(held) == mine
    held.js("said.length = 0")
    press(held, "#cv-go")
    held.wait("said.some(x => x[0] === 'run')", 3)
    assert [x for x in held.js("said") if x[0] == "run"] == [["run", chosen]]


def test_a_press_on_the_button_while_the_focus_is_on_another_way(held):
    """The first press counts, and it is for the chosen way."""
    press(held, '[data-mode="8"]')
    held.wait("Convert.plan.way?.n === 8 && !Convert.waiting")
    held.move(5, 850)                                                  # (the pointer is not in the list: only the focus is)
    held.js("$('[data-mode=\"3\"]').focus()")
    held.wait(TITLE + " === 'What would happen'", 10)
    x, y = at(held, "#cv-go")
    held.js("said.length = 0")
    held.move(x, y)
    assert held.js(TITLE) == "What will happen" and held.js("document.activeElement.dataset.mode") == "3"
    press(held, "#cv-go", 0.1)
    held.wait("said.some(x => x[0] === 'run')", 3)
    assert [x for x in held.js("said") if x[0] == "run"] == [["run", 8]]


def test_the_focus_leaves_the_list_by_tab(held):
    tab = lambda: [held.cdp("Input.dispatchKeyEvent", type=k, key="Tab", code="Tab", windowsVirtualKeyCode=9) for k in ("rawKeyDown", "keyUp")]
    press(held, '[data-mode="8"]')
    held.wait("Convert.plan.way?.n === 8 && !Convert.waiting")
    held.move(5, 850)
    held.js("$('[data-mode=\"6\"]').focus()")
    held.wait(TITLE + " === 'What would happen'", 10)
    tab()                                                              # 7
    held.wait("Ways.peeked?.way?.n === 7", 10)
    for _ in range(5):                                                 # close, menu, more options, ..., the button
        tab()
        assert held.js(TITLE) == "What will happen", held.js("document.activeElement.outerHTML.slice(0, 80)")
    time.sleep(0.4)
    assert held.js(TITLE) == "What will happen"


def test_an_answer_that_comes_after_the_choice_is_dropped(held):
    held.js("window.post = async (u, b) => { const r = await realPost(u, b); if (u === 'plan' && b.way?.n === 5) await new Promise(k => setTimeout(k, 700)); return r; }")
    glide(held, at(held, '[data-mode="5"]'))
    time.sleep(0.2)
    press(held, '[data-mode="8"]')
    held.wait("Convert.plan.way?.n === 8 && !Convert.waiting")
    time.sleep(0.9)
    assert held.js(TITLE) == "What will happen" and held.js("Ways.peeked") is None


# --- high contrast, large letters -------------------------------------------------------------------------------

def test_what_is_chosen_is_seen_in_high_contrast(page):
    fresh(page)
    page.js("$('#ways-open').click(); $('[data-mode=\"8\"]').click()")
    ready(page, "Convert.plan.way?.n === 8")
    page.cdp("Emulation.setEmulatedMedia", features=[{"name": "forced-colors", "value": "active"}])
    try:
        look = lambda css: page.js(f"(() => {{ const c = getComputedStyle($({json.dumps(css)})); return [c.outlineStyle, c.outlineColor, c.backgroundColor, c.borderTopStyle]; }})()")
        for on, off in ((".way.on", ".way:not(.on)"), (".tasks .on", ".tasks button:not(.on)")):
            assert look(on)[0] == "solid" and look(off)[0] == "none", on
        assert look(".way.on .round")[2] != look(".way:not(.on) .round")[2] and look('.switch .on')[2] != look('.switch button:not(.on)')[2]
        assert look("#cv-go")[3] == look(".way:not(.on) .round")[3] == "solid"
    finally:
        page.cdp("Emulation.setEmulatedMedia", features=[])


def test_the_number_of_a_way_is_whole_with_large_letters(page):
    page.resize(1000, 640)
    page.js("document.documentElement.style.setProperty('--t', 2)")
    try:
        for lang in ("pt", "en"):
            fresh(page, lang)
            page.js("$('#ways-open').click()")
            cut = page.js("$$('.switch .mode').filter(m => { const a = m.getBoundingClientRect(), b = m.closest('.switch').getBoundingClientRect(); return a.right > b.right + .5 || a.left < b.left || a.width < 10; }).map(m => m.textContent)")
            assert cut == [], lang
    finally:
        page.js("document.documentElement.style.removeProperty('--t')")
        page.resize(1200, 860)


def test_by_the_keyboard(page):
    fresh(page)
    page.js("$('#ways-open').click()")
    at = lambda: page.js("document.activeElement.dataset.line || document.activeElement.dataset.mode || document.activeElement.id")
    key = lambda k: page.js(f"document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {{ key: '{k}', bubbles: true, cancelable: true }}))")
    assert at() == "new" and page.js("$$('.goes .to').map(b => b.tabIndex)") == [0, -1, -1, -1, -1, -1]       # one stop for the whole list
    key("ArrowDown")
    ready(page, "Convert.plan.way?.n === 8")
    assert at() == "beside" and page.js("document.activeElement.ariaLabel") == "Next to each photo, mode 8, with subfolders"
    for line, n in (("sub", 3), ("sibling", 5)):
        key("ArrowDown")
        ready(page, f"Convert.plan.way?.n === {n}")
        assert at() == line
    key("ArrowDown")                                                    # this one asks for a folder: it waits for Enter
    assert at() == "flat" and way(page) == [5, ""]
    key("ArrowDown")
    ready(page, "Convert.plan.way?.n === 6")
    assert at() == "export"
    key("ArrowDown")
    ready(page, "Convert.plan.way == null")
    assert at() == "new"
    assert page.js("$('[data-mode=\"0\"]').ariaLabel") == "Next to each photo, mode 0, this folder only" and page.js("$('.goes').getAttribute('role')") == "radiogroup"


def test_all_in_one_folder_asks_for_it_first(page, tmp_path):
    fresh(page)
    page.js("""window.post = async (u, b = {}) => { if (u === 'out') { asked.push(b); return b.way === 2 && window.gives ? { out: gives } : { cancelled: true }; }
        if (u === 'plan' && b.way?.n === 2) return { ...await realPost('plan', { ...b, way: null }), way: b.way, out: gives, left: [], left_n: 0 }; return realPost(u, b); }""")
    try:
        page.js("asked.length = 0; window.gives = ''; $('#ways-open').click(); $('[data-line=flat]').click()")
        page.wait("asked.length === 1")
        assert way(page) is None and page.js("asked[0]") == {"task": "masters", "way": 2, "title": "Choose the one folder for all of them"}
        page.js("window.gives = 'E:\\\\All'; $('[data-line=flat]').click()")
        page.wait("Convert.plan?.way?.n === 2 && !Convert.waiting")
        assert way(page) == [2, ""] and page.js("$('.way.on .folder').textContent") == "E:\\All" and page.js("$('#way-flat').textContent") == "Change the folder"
    finally:
        page.js("window.post = realPost; Ways.reset()")


# --- the room ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("w,h,large,under", [(1200, 860, 1, False), (1000, 640, 1, True), (1200, 860, 2, True), (1920, 1080, 1, False)])
def test_the_switch_goes_under_its_label_where_the_room_is_narrow(page, w, h, large, under):
    page.resize(w, h)
    page.js(f"document.documentElement.style.setProperty('--t', {large})")
    try:
        fresh(page, "pt")
        page.js("$('#ways-open').click(); $('[data-mode=\"7\"]').click()")
        ready(page, "Convert.plan.way?.n === 7")
        at = page.js("$$('.way').map(w => { const a = $('.to', w).getBoundingClientRect(), c = $('.c', w).getBoundingClientRect(), b = $('#cv').getBoundingClientRect(); return [c.top >= a.bottom - 1, c.right <= b.right + 1 && c.left >= b.left, w.scrollWidth <= w.clientWidth + 1]; })")
        assert [x[0] for x in at] == [under] * 6 and all(x[2] for x in at) and (large > 1 or all(x[1] for x in at))
        lefts = page.js("$$('.way .c').map(c => Math.round(c.firstElementChild.getBoundingClientRect().left))")
        assert len(set(lefts)) == 1                                     # all of them begin at one line
        text = page.js("$$('.switch button, .way b').filter(b => b.scrollWidth > b.clientWidth + 1).map(b => b.textContent)")
        assert text == []
    finally:
        page.js("document.documentElement.style.removeProperty('--t')")
        page.resize(1200, 860)


def test_many_folders_and_long_names(page):
    fresh(page)
    lines = [{"in": "", "name": "Trip\\", "n": 0, "new": 0, "fresh": False}] + [{"in": "├ ", "name": f"{n:03} a day with a very long name in the mountains\\", "n": 1, "new": 1, "fresh": False} for n in range(300)]
    page.js(f"Ways.all = false; Convert.plan.tree = {json.dumps(lines)}; Convert.panel()")
    assert page.js("$$('.tree p').length") == 6 and "and 296 more folders" in panel(page)
    assert page.js("$('.tree p:nth-child(2) .f').textContent") == "000 a day with…mountains\\" and page.js("$('.tree').scrollWidth <= $('.tree').clientWidth")
    page.js("$('#tree-all').click()")
    assert page.js("$$('.tree p').length") == 301
    page.js("$('#tree-all').click()")
    assert page.js("$$('.tree p').length") == 6


# --- the end -------------------------------------------------------------------------------------------------------

@needs
def test_a_run_from_the_page(page):
    fresh(page)
    page.js("$('#way-hint').click()")
    ready(page, "Convert.plan.way?.n === 6")
    page.js("Convert.opts.masters.verify = false; Convert.opts.masters.e = 1; Convert.refresh()")
    page.js("new Promise(ok => setTimeout(ok, 50))")
    ready(page)
    page.js("$('#cv-go').click()")
    page.wait("Convert.run && !Convert.busy", 90)
    text = page.js("$('#cv').innerText")
    assert "8 photos converted" in text and "Keep it up to date" not in text  # (photos outside of the export folders were left out)
    page.js("go('history')")
    page.wait("$('#hs ul.past li')")
    assert "_EXPORT\\16B_JXL" in page.js("$('#hs').innerText").replace("Trip\\Beach\\", "")
    page.js("go('convert'); Convert.showSetup = true; Convert.plan = null; Ways.pick(6)")
    ready(page, "Convert.plan.way?.n === 6")
    assert "8 have a file of that name there already; nothing is replaced" in panel(page) and page.js("$('#cv-go').disabled")
    page.js("Ways.pick(7, 'nowhere')")
    ready(page, "Convert.plan.way?.sub === 'nowhere'")
    assert "No photo is in an export folder." in panel(page) and page.js("$('#cv-go').disabled")
    page.js("Ways.reset(); Convert.run = null")


@LANGS
def test_the_words_of_the_end_and_of_history(page, lang):
    en = lang == "en"
    page.js(f"language('{lang}')")
    r = {"kind": "convert", "task": "masters", "at": 1.7e9, "spent": 5, "from": "E:\\Trip", "folder": "E:\\Trip", "way": {"n": 3, "sub": ""}, "folders": [f"E:\\Trip\\{d}\\JXL_16bits" for d in "abc"], "folders_n": 12, "ok": 40, "id": "x", "notes": 0}
    text = page.js(f"History.run({json.dumps(r)}).textContent")
    assert "E:\\Trip\\a\\JXL_16bits" in text and ("and 9 more folders" if en else "e mais 9 pastas") in text
    assert page.js("t('way.last', { a: Ways.said({ n: 7, sub: 'TIFF16' }), n: '7' })") == \
        ("As last time: Inside the export folders, only TIFF16 (mode 7)" if en else "Como da última vez: Dentro das pastas de exportação, só TIFF16 (modo 7)")
    page.js("language('en')")


@LANGS
def test_what_was_made_here_is_left_out_and_said(page, lang):
    """Photos shows them; Convert leaves them out in one line, with the way back; ticked by hand they are photos."""
    page.js("window.kept = App.photos; $('#toast').hidden = true")
    try:
        page.js("""(() => { const p = structuredClone(kept), t = p.items.filter(i => i.kind === 'tiff'); p.id = 'x1';
            t.slice(0, 8).forEach((i, n) => { i.from = n < 5 ? 'TIFF_16bits' : 'converted_jpg'; }); window.post = async (u, b = {}) => { if (u === 'plan') window.last = b; return realPost(u, b); }; Photos.set(p); })()""")
        fresh(page, lang)
        n = page.js("Photos.chosen().length")
        assert page.js("Convert.sources.length") == n - 8 and page.js("last.made") == []
        a = "TIFF_16bits and converted_jpg" if lang == "en" else "TIFF_16bits e converted_jpg"
        assert page.js("$('#cv-made').textContent") == (f"8 were made from other photos here ({a}) and are left out. Include" if lang == "en" else f"8 foram feitas de outras fotos daqui ({a}) e ficam de fora. Incluir")
        press(page, "#cv-include")
        page.wait("last.made.length && !Convert.waiting")
        assert page.js("last.made") == ["tiff"] and page.js("Convert.sources.length") == n and page.js("$('#cv-include').textContent") == ("Leave out" if lang == "en" else "Deixar de fora")
        press(page, "#cv-include")
        page.wait("!last.made.length && !Convert.waiting")
        page.js("go('photos'); for (const on of [false, true]) { const b = $$('#found .check input')[0]; b.checked = on; b.dispatchEvent(new Event('change')); } go('convert')")
        page.wait("last.made.length && !Convert.waiting")
        assert page.js("last.made") == ["tiff"] and page.js("$('#cv-made')") is None      # chosen by hand: no question
        page.js("(() => { const p = structuredClone(App.photos); p.items.forEach(i => { i.from = null; }); window.last.made = []; Photos.set(p); Convert.refresh(); })()")
        page.wait("last.made.length && !Convert.waiting")
        assert page.js("last.made") == ["tiff"]                        # nor has any of them to be read first
        # Nothing but such files is ticked: then they are what somebody wants to convert.
        page.js("(() => { const p = structuredClone(kept); p.id = 'x2'; p.items = p.items.filter(i => i.kind === 'tiff'); p.items.forEach(i => { i.from = 'TIFF_16bits'; }); Photos.set(p); })()")
        assert page.js("[Convert.sources.length, $('#cv-made')]") == [12, None]
        # TIFFs that came back: the JXLs they were made from stay chosen, and are what the page begins with.
        page.js("(() => { const p = structuredClone(kept), more = p.items.filter(i => i.kind === 'tiff').map(i => ({ ...i, id: i.id + 'j', kind: 'jxl' })); p.id = 'x3'; p.items.forEach(i => { if (i.kind === 'tiff') i.from = 'TIFF_16bits'; }); p.items = p.items.filter(i => i.kind === 'tiff').concat(more); p.kinds = { tiff: p.kinds.tiff, jxl: { ...p.kinds.tiff, jpeg: 0 } }; Photos.set(p); })()")
        assert page.js("[[...App.kinds], [...Convert.kinds], Convert.tasks[0]]") == [["tiff", "jxl"], ["jxl"], "tiff"]
        # That is known only later, when they were read: first the TIFFs are chosen; then the JXLs, but for a choice of the user's own.
        for own in (False, True):
            page.js(f"window.late = App.photos; (() => {{ const p = structuredClone(late); p.id = 'y{own}'; p.done = true; p.items.forEach(i => {{ i.from = null; }}); Photos.set(p); }})()")
            assert page.js("[...App.kinds]") == ["tiff"]
            if own:
                page.js("App.kindsTouched = true")
            page.js(f"(() => {{ const p = structuredClone(late); p.id = 'y{own}'; p.done = true; Photos.set(p); }})()")
            assert page.js("[...App.kinds]") == (["tiff"] if own else ["tiff", "jxl"])
        page.js("App.kindsTouched = false")
    finally:
        page.js("window.post = realPost; Photos.set(kept); Convert.include = false; go('photos')")


@LANGS
def test_while_photos_are_compared_and_what_the_end_says(page, lang):
    en = lang == "en"
    fresh(page, lang)
    page.js("window.kept = Convert.plan; Convert.plan = { ...kept, reading: true, comparing: 128 }; Convert.paint()")
    assert ("128 photos are being compared with them, byte by byte" if en else "128 fotos estão sendo comparadas com eles, byte por byte") in panel(page) and page.js("$('#cv-panel .primary').disabled")
    # What has its name there and is not it as it is now: never among those that are there, and by name.
    old = lambda **k: page.js(f"Convert.plan = {{ ...kept, ...{json.dumps({'todo': 0, 'exists_n': 2, 'exists': [], 'old': [{'name': 'a.tif', 'folder': 'x', 'why': 'why.older'}], 'older_n': 0, 'differs_n': 0, 'there': 'JXL', **k})} }}; Convert.paint()") or [page.js("$('#cv-panel .old summary').textContent"), page.js("$('#cv-panel .old').open"), page.js("$('#cv-panel .old ul').innerText"), page.js("$('#cv-panel').innerText")]
    a, is_open, names, all_ = old(older_n=6)
    assert a == ("6 have a newer date than the JXL of their name that is there: it may hold an older version, or another photo. Nothing is replaced. To convert them, choose another folder; Sync replaces the JXLs of TIFFs that were saved again, if it is set up for this one." if en else
                 "6 têm data mais nova que a do JXL com o nome delas que está lá: ele pode guardar uma versão antiga, ou outra foto. Nada é trocado. Para convertê-las, escolha outra pasta; a Sincronização troca os JXLs de TIFFs que foram salvos de novo, se estiver montada para esta.")
    assert is_open and "a.tif" in names and "0" not in names and all_.index(a[:20]) < all_.index("2 have a file" if en else "2 já têm um arquivo")
    a, *_ = old(older_n=1, differs_n=1, there="JPEG", task="masters")
    assert ("1 has a newer date than the JPEG" in a and "1 is not in the JPEG of its name" in a) if en else ("1 tem data mais nova que a do JPEG" in a and "1 não está no JPEG com o nome dela" in a)
    a, *_ = old(older_n=1, old=[{"name": "a.jpg", "folder": "x", "why": "why.older"}])                # Sync leaves such JPEGs alone, so nobody is sent there
    assert ("Sync" if en else "Sincroniza") not in a
    page.js("Convert.plan = { ...kept, reading: true, comparing: 0, checking: 12 }; Convert.paint()")
    assert ("12 have a file of their name there already: seeing" if en else "12 já têm lá um arquivo com o seu nome: vendo") in panel(page)
    # No size, and no word about room, while the photos are still being read.
    page.js("App.photos.done = false; Convert.plan = { ...kept, reading: false, free: 1, work: { short: true, need: 9, free: 1, drive: 'E:' } }; Convert.paint()")
    now = panel(page)
    assert ("Working out the size" if en else "Calculando o tamanho") in now and " MB" not in now and " KB" not in now and not page.js("$('#work-short') || $('#cv-panel .note.bad')")
    page.js("App.photos.done = true; Convert.paint()")
    assert page.js("!!$('#work-short') && !!$('#cv-panel .note.bad')")
    # The folder of last time.
    page.js("window.sent = []; window.post = async (u, b) => { sent.push([u, b]); return u === 'out' ? { out: 'F:\\\\Other', n: null } : realPost(u, b); }; Ways.reset(); Convert.plan = kept; Ways.info = { names: {}, no: {}, subs: {}, hint: { k: 'folder', n: null, sub: '', out: 'F:\\\\Other' } }; Convert.where()")
    assert page.js("$('#way-hint').textContent") == ("As last time: F:\\Other" if en else "Como da última vez: F:\\Other")
    page.js("$('#way-hint').click()")
    page.wait("sent.some(x => x[0] === 'plan') && !Convert.waiting")
    assert page.js("sent[0]") == ["out", {"task": "masters", "last": True}] and page.js("Ways.way") is None
    page.js("window.post = realPost; Ways.reset()")
    for n in (200, 1):
        page.js(f"Convert.plan = {{ ...kept, reading: true, comparing: 0, proving: {n} }}; Convert.paint()")
        assert {200: "200 files may have been made from other photos here" if en else "200 arquivos podem ter sido feitos de outras fotos daqui", 1: "It is being read to see whether it was changed since" if en else "Está sendo lido para ver se foi mudado desde então"}[n] in panel(page) and page.js("$('#cv-panel .primary').disabled")
    page.js("window.asks = 0; window.post = (u, b) => { asks += u === 'plan'; return realPost(u, b); }; emit('compared', {})")
    page.wait("asks === 1 && !Convert.waiting && !Convert.plan.reading")      # it hears that they are through
    page.js("window.post = realPost")
    r = {"state": "done", "task": "masters", "ok": 1, "total": 1, "done": 1, "failed_n": 0, "kept_n": 0, "skipped_n": 0, "in": 100, "out": 50, "spent": 2, "failed": [], "kept": [], "skipped": [], "notes": [], "unfit": [], "last": [], "proven": 0, "folder": "E:\\Trip - JXL masters",
         "made": {"n": 3, "a": ["TIFF_16bits"], "beside": False}, "keep": True, "whole": True, "lanes": 1, "asked": 1, "not_started": 0}
    for keep in (True, False):                       # would a routine take them? (results.py: a_routine_takes)
        page.js(f"Convert.run = {json.dumps({**r, 'keep': keep})}; Convert.showSetup = false; Convert.render()")
        assert page.js("$('#run-made').textContent") == ("3 were left out: they were made from other photos here (TIFF_16bits)." if en else "3 ficaram de fora: foram feitas de outras fotos daqui (TIFF_16bits).") + (
            "" if not keep else " That is why this folder can't be kept up to date from here: a routine would take them too." if en else " Por isso não dá para manter esta pasta em dia por aqui: a rotina as levaria junto.")
    page.js("Convert.run = null; Convert.showSetup = true")


@LANGS
def test_the_words_for_one_and_for_another_distance(page, lang):
    page.js(f"language('{lang}')")
    say = lambda k, v: page.js(f"t('{k}', {json.dumps(v)})")
    v = {"n": 1, "a": "_EXPORT", "b": "P", "of": 4}
    assert say("way.auto", v) == ("1 of the 4 photos is in an _EXPORT folder. Put the new file in there?" if lang == "en" else "1 das 4 fotos está numa pasta _EXPORT. Quer o arquivo novo lá dentro?")
    assert "_EXPORT\\P" in say("way.auto.only", v) and "_EXPORT\\P" in say("way.auto.only", {**v, "n": 2})
    fresh(page, lang)
    page.js("Convert.plan.there_d = [[1, 6], [0, 1]]; Convert.paint()")
    assert page.js("$$('.there-d').map(p => p.textContent)") == (["6 are there already, at distance 1.", "1 is there already, lossless."] if lang == "en" else ["6 já estão lá, na distância 1.", "1 já está lá, sem perdas."])


@LANGS
def test_a_library_that_was_moved_is_one_line(page, lang):
    """9,000 photos whose JXLs name another folder: a number, the first names, and the others by a press."""
    fresh(page, lang)
    dot = "." if lang == "pt" else ","
    rows = json.dumps([{"id": str(n), "name": f"p{n:04}.tif", "folder": "a"} for n in range(500)])
    page.js("window.line = Convert.moved({ moved_n: 9000, moved: %s }); $('#cv-panel .scroll').append(line)" % rows)
    said = page.js("$('summary', line).innerText")
    assert page.js("line.open") is False and f"9{dot}000" in said and "p0000.tif, p0001.tif, p0002.tif" in said and "p0003" not in said and said.endswith("Ver todas" if lang == "pt" else "See all")
    page.js("$('summary', line).click()")
    assert page.js("line.open && $$('li', line).length") == 501 and f"8{dot}500" in page.js("$('li:last-child', line).textContent")
    assert page.js("$('ul', line).clientHeight") <= 230                # it scrolls within itself
    item = {"state": "failed", "name": "p0000.tif, p0001.tif, p0002.tif", "folder": "E:\\x", "why": "", "key": "why.there_other_many", "a": 9000,
            "names": [f"p{n:04}.tif" for n in range(500)], "class": "damaged", "at": 1.8e9, "task": "masters", "kind": "convert"}
    page.js("window.line = History.item(%s, 'x', 0, true)" % json.dumps(item))
    assert page.js("$('details', line).open") is False and page.js("$$('details li', line).length") == 501 and f"9{dot}000" in page.js("$('p', line).textContent")
    page.js("language('en')")
