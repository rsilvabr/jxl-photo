"""The page itself, in a headless browser: the numbers a user types, the ladder
of a JPEG, the size and sharpening that Compare and Convert share, and every
word at the end of a run of Today."""
import inspect
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("imagecodecs")

from gui import convert, paths  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_gui_server import measures  # noqa: E402

pytestmark = pytest.mark.skipif(not EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))),
                                reason="needs a browser and the tools")


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    from PIL import Image
    d = tmp_path_factory.mktemp("page")
    r = np.random.default_rng(1)
    for n in range(2):
        Image.fromarray(r.integers(90, 160, (480, 640, 3), np.uint8)).save(d / f"{n}.jpg", quality=70)
    with drive.Session([d], data=d / "data", size=(1440, 1100)) as s:
        s.js("language('en'); App.state.settings.hinted = true")
        s.wait("App.photos?.done")
        yield s
        assert not [x for x in s.log if "409" not in x], s.log


def test_what_happens_while_the_page_starts_is_not_lost(tmp_path):
    """A small folder is read before the page has its first answer drawn: the
    page heard nothing of it, and waited for ever."""
    from PIL import Image
    (tmp_path / "few").mkdir()
    Image.new("RGB", (64, 48), (90, 120, 60)).save(tmp_path / "few" / "a.png")
    with drive.Session([tmp_path / "few"], data=tmp_path / "data") as s:
        s.wait("App.photos?.done")
        s.cdp("Page.addScriptToEvaluateOnNewDocument", source="""{
            const real = window.fetch;
            window.fetch = async (u, o) => {
                if (u !== "/api/state") return real(u, o);
                await real("/api/recent", { method: "POST", headers: { ...o.headers, "Content-Type": "application/json" }, body: '{"n": 0}' });
                const state = await (await real(u, o)).json();
                state.photos.done = false;                                        // asked in the middle of the reading ...
                await new Promise(ok => setTimeout(ok, 4000));                    // ... which is over when the answer arrives
                return { json: () => state };
            }; }""")
        s.js("window.old = 1")
        s.cdp("Page.reload")
        s.wait("!window.old && document.documentElement?.dataset.ready", 30)
        s.wait("App.photos.done && App.photos.items.length === 1", 5)
        assert not s.log, s.log


def opened(s, kind="jpeg", size=5500, sizes=None, name="0"):
    """A photo on the ladder with these sizes: {distance: KB}. No encoder decides."""
    s.js("window.realAsk ??= Compare.ask; Compare.ask = async () => {}; go('compare'); clearTimeout(Compare.recipeTimer); Compare.scope = 'photo'; Compare.opening = null; Compare.bad = ''")
    s.js("App.kinds = new Set(['%s'])" % kind)
    s.js("Compare.photo = {id: 'made up', w: 640, h: 480, levels: 2, tile: 256, bits: %d, profile: '', kind: '%s', treat: '', size: %d, copy: null, results: []}"
         % (16 if kind == "tiff" else 8, kind, size * 1024))
    s.js("Compare.results.clear(); for (const [d, k] of %s) Compare.results.set(Compare.key(d), k ? {d, e: Compare.e, state: 'done', size: k * 1024, parts: []} : {d, e: Compare.e, state: 'error', size: 0, error: 'cjxl: JxlEncoderProcessOutput failed. | EncodeImageJXL() failed.', parts: []}); Compare.paint()"
         % json.dumps(list((sizes or {}).items())))


def rows(s):
    return {float(d): (n, idle, w) for d, n, idle, w in s.js(
        "$$('#ladder button').map(b => [b.dataset.d, $('.n', b).textContent, b.classList.contains('idle'), parseFloat($('u', b).style.width)])")}


REDUCED = [0, 0.3, 0.5, 0.7, 1, 2, 5, 10, 15]
OF_JPEG = [0, 0.5, 1, 2, 5, 10, 15]                             # of a JPEG: 0.3 gives up the way back and saves little more than 0, and 0.7 is close to 0.5
HIS = {0: 4500, 0.5: 9400, 1: 4800, 2: 3800, 5: 1900}


def test_both_sides_clean_a_number_the_same_way(page):
    ds = [-1, 0, 0.01, 0.029, 0.03, 0.04, 0.05, 0.123, 0.3, 1, 2.999, 3, 5, 7.333, 10, 24.999, 25, 25.01, 99, 1e5]
    assert page.js(f"{ds}.map(d => cleanDistance(d))") == [convert.clean_distance(d) for d in ds]
    fine = [*ds, 0.004, 0.006, 0.014, 0.016, 0.02, 0.031]
    assert page.js(f"{fine}.map(d => cleanDistance(d, true))") == [convert.clean_distance(d, True) for d in fine]
    ns = [1, 319, 320, 321, 3072, 19999, 20000, 20001]
    assert page.js(f"{ns}.map(cleanLong)") == [convert.clean_options("phone", {"long": n})["long"] for n in ns]
    assert page.js("['0,05', ' 3 ', '2.5', '.5', 'x', '', '1,2,3', '-1', '1e3'].map(x => { const v = typed(x); return isNaN(v) ? null : v; })") == \
        [0.05, 3, 2.5, 0.5, None, None, None, None, None]
    assert page.js("[0, 0.05, 1, 25].map(d => Math.round(Compare.fromSlider(Compare.toSlider(d)) * 100) / 100)") == [0, 0.05, 1, 25]


def test_a_jpeg_step_is_judged_by_its_size(page):
    opened(page, sizes=HIS)
    r = rows(page)
    assert list(r) == OF_JPEG and [d for d, x in r.items() if x[1]] == [0.5, 1]
    assert r[0][0] == "Lossless, recommended" and {r[d][0] for d in (0.5, 1)} == {"Bigger than lossless"}
    assert not any("Master" in x[0] for x in r.values())
    assert r[0.5][2] == 100 and abs(r[1][2] - 51.1) < 0.1 and abs(r[0][2] - 47.9) < 0.1      # the largest result is the measure where it is larger than the photo
    opened(page, sizes={**HIS, 0.5: 4400, 1: 4200})                                # a gain everywhere: nothing dimmed
    r = rows(page)
    assert not any(x[1] for x in r.values()) and r[0.5][0] == "Looks the same as the JPEG"
    opened(page, sizes={**HIS, 2: 4500})                                                       # as large is no gain either
    assert rows(page)[2][1]


LIGHTER = r"light|small|tiny|\bleve|\bmenor|mínimo"


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("kind", ["jpeg", "jxl", "the folder"])
def test_nothing_is_promised_of_a_size_before_it_is_known(page, lang, kind):
    """A JPEG is small already: a step said "a lighter file" for seconds, and then "Bigger than lossless"."""
    page.js(f"language('{lang}'); window.items = App.photos.items; App.photos.items = items.map(i => ({{...i, stored: 'lossy'}}))")
    try:
        opened(page, "jxl" if kind == "jxl" else "jpeg")
        page.js("Compare.photo.stored = 'lossy'; App.kinds = new Set(['jpeg']); Compare.scope = %s; Compare.estimates = {}; Compare.paint()" % ("'folder'" if kind == "the folder" else "'photo'"))
        steps = REDUCED if kind == "jxl" else OF_JPEG
        assert list(rows(page)) == steps
        said = page.js("$$('#ladder button').map(b => $('.n', b).textContent + ': ' + $('.m', b).textContent)")
        assert len(said) == len(steps) and [x for x in said if re.search(LIGHTER, x)] == []
        assert page.js("$$('#ladder button').every(b => $('.m', b).textContent !== '')")
    finally:
        page.js("App.photos.items = items; Compare.scope = 'photo'; language('en')")


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_one_quiet_line_says_the_kind_and_what_is_recommended(page, lang):
    """The recommendations are the program's own defaults; where it has none, only the kind is said."""
    page.js(f"language('{lang}'); window.items = App.photos.items")
    want = {
        "jpeg": ("JPEG · recommended: 0, lossless", "JPEG · recomendado: 0, sem perdas", 0),
        "tiff 16": ("TIFF, 16-bit · recommended: 0.1 · 0.05 for extra care, 0.3 for less space", "TIFF, 16 bits · recomendado: 0,1 · 0,05 para mais cuidado, 0,3 para menos espaço", 0.1),
        "tiff 8": ("TIFF, 8-bit · recommended: 0, lossless · it is small enough without loss", "TIFF, 8 bits · recomendado: 0, sem perdas · ele já fica pequeno sem perdas", 0),
        "scan": ("Film scan · recommended: 0, lossless · it can only be redone by scanning again", "Scan de filme · recomendado: 0, sem perdas · só dá para refazer escaneando de novo", 0),
        "scan, a guess": ("Treated as a film scan · recommended: 0, lossless", "Tratado como scan de filme · recomendado: 0, sem perdas", 0),
        "png, no smaller": ("PNG", "PNG", None),
        "scan at 0.1": ("Film scan", "Scan de filme", None),                                  # the settings of the scripts say so
        "png": ("PNG · recommended: 0, lossless · Convert keeps PNGs without loss", "PNG · recomendado: 0, sem perdas · o Converter guarda PNGs sem perdas", 0),
        "jxl": ("JXL", "JXL", None),
        "being read": ("TIFF, 16-bit", "TIFF, 16 bits", None),                                 # it may still turn out to be a scan
        "odd": ("JPEG", "JPEG", None), "no smaller": ("JPEG", "JPEG", None)}
    word = {"en": ", recommended", "pt": ", recomendado"}[lang]
    try:
        for k, (en, pt, best) in want.items():
            opened(page, {"scan at 0.1": "tiff", "scan": "tiff", "scan, a guess": "tiff", "png, no smaller": "png", "being read": "tiff", "odd": "jpeg", "no smaller": "jpeg"}.get(k, k.split()[0]), 5500, {"odd": {0: 0}, "no smaller": {0: 5600}, "png, no smaller": {0: 5600}}.get(k))
            more = {"tiff 8": "bits: 8, treat: '8bit'", "scan": "treat: 'scan', scan_d: 0", "scan, a guess": "treat: 'scan', scan_d: 0, guess: true", "scan at 0.1": "treat: 'scan', scan_d: 0.1"}.get(k, "")
            page.js(f"App.photos.done = {json.dumps(k != 'being read')}; Object.assign(Compare.photo, {{{more}}}); Compare.d = 1; Compare.paint()")
            assert page.js("[$('#cmp-kind').textContent, $('#cmp-kind').hidden]") == [en if lang == "en" else pt, False], k
            r = rows(page)
            assert [d for d, x in r.items() if word in x[0]] == ([] if best is None else [best]), (k, r)
        opened(page, "jpeg")
        page.js("Compare.scope = 'copy'; Compare.paint()")
        assert page.js("$('#cmp-kind').hidden")                                              # a smaller copy has a recipe of its own
    finally:
        page.js("App.photos.done = true; Compare.scope = 'photo'; language('en')")


def test_of_a_folder_the_word_stands_where_the_photos_go(page):
    """Convert keeps PNGs, film scans and 8-bit TIFFs without loss, whatever the distance."""
    opened(page)                                                                             # (else the page would open one of those made up below)
    page.js("window.items = App.photos.items")
    try:
        for some, best in ((["png"], 0), (["png", "8bit", "scan"], 0), (["tiff", "8bit"], 0.1), (["scan at 0.1"], 0.1), (["tiff"], 0.1)):
            page.js("App.photos.items = %s.map((k, n) => ({...items[0], id: 'x' + n, kind: k === 'png' ? 'png' : 'tiff', treat: k.split(' ')[0].replace(/^(png|tiff)$/, ''), scan_d: k === 'scan' ? 0 : 0.1}))" % json.dumps(some))
            page.js("App.kinds = new Set(App.photos.items.map(i => i.kind)); go('compare'); Compare.scope = 'folder'; Compare.estimates = {}; Compare.ladder()")
            assert [d for d, x in rows(page).items() if x[0].endswith(", recommended")] == [best], some
    finally:
        page.js("App.photos.items = items; App.kinds = new Set(['jpeg']); Compare.scope = 'photo'")


def test_of_a_jpeg_the_steps_with_loss_stand_below_a_heading(page):
    where = "[...$('#ladder').children].map(e => e.dataset.d ?? e.textContent)"
    opened(page, "jpeg", sizes=HIS)
    assert page.js(where) == ["0", "Compress again, with more loss", "0.5", "1", "2", "5", "10", "15"]
    page.js("language('pt')")
    assert page.js(where)[1] == "Recomprimir com mais perdas"
    page.js("language('en')")
    assert page.js("$$('#ladder [role=radio]').length") == 7 and page.js("$('#ladder p').getAttribute('role')") == "presentation"
    page.js("Compare.choose(0); Compare.stepStop(1)")
    assert page.js("[Compare.d, $('#ladder .on').dataset.d]") == [0.5, "0.5"]
    opened(page, "jxl", 1000, {0: 4000})
    page.js("Compare.paint()")
    assert "p" not in page.js("[...$('#ladder').children].map(e => e.localName)")
    opened(page, "tiff", 100000, {0: 60000})
    assert page.js("$('#ladder p')") is None and page.js("$$('#ladder button').length") == len(LADDER)


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_the_words_for_a_jpeg(page, lang):
    """The owner, 26 December: "can be smaller still" read as if the size were the loss, and "the same JPEG" as if nothing were compressed."""
    en = lang == "en"

    def line(d):
        return page.js(f"(b => [$('.n', b).textContent, $('.m', b).textContent])($$('#ladder button').find(b => +b.dataset.d === {d}))")
    page.js(f"language('{lang}')")
    try:
        name, mark = ("Lossless", ", recommended") if en else ("Sem perdas", ", recomendado")
        back = ("The same JPEG{}: it can come back, byte for byte" if en else "O mesmo JPEG{}: pode voltar, byte por byte").format
        opened(page, "jpeg")
        assert line(0) == [name + mark, back("")]                                            # not made yet: nothing is promised
        opened(page, "jpeg", sizes={0: 4500})
        assert line(0) == [name + mark, back(", smaller" if en else ", menor")]
        opened(page, "jpeg", sizes={0: 5500})
        assert line(0) == [name + mark, back("")]                                            # as large
        opened(page, "jpeg", sizes={0: 5600})
        assert mark not in line(0)[0] and not re.search("smaller|menor", " ".join(line(0)))
        opened(page, "jpeg", sizes={0: 4500})
        same = "Looks the same as the JPEG" if en else "Visualmente igual ao JPEG"
        assert line(0.5) == [same, page.js("t('d.0.5.m')")]
        page.js("Compare.results.set(Compare.key(0.5), {d: 0.5, e: Compare.e, state: 'done', size: 1000, score: 60, parts: []}); Compare.paint()")
        assert line(0.5) == [same, page.js("t('d.harder')")]
        # A JXL that holds one: what is made of it at 0 is a copy, and nothing is recommended.
        opened(page, "jxl", sizes={0: 9000})
        page.js("Compare.photo.treat = 'jpeg'; Compare.photo.size = 1e8; Compare.paint()")
        assert line(0) == [name, page.js("t('d.0.jxl.m')")] and line(0.5)[0] == same
        assert page.js("$('#ladder p').textContent") == ("Compress again, with more loss" if en else "Recomprimir com mais perdas") and page.js("$('#ladder .rec') === null")
        # All others keep their words, and so do the menus.
        opened(page, "tiff", 100000, {0: 60000})
        assert line(0.5)[0] == ("Visually lossless" if en else "Visualmente sem perdas")
        assert page.js("t('d.0.1')") == ("Masters (recommended)" if en else "Masters (recomendado)")
    finally:
        page.js("language('en')")


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_the_mark_of_what_is_recommended(page, theme):
    """Its own colour, for amber means "chosen now"; filled for a JPEG, an outline for the others; whole at every size of the window."""
    def light(v):
        c = [int(v[i:i + 2], 16) / 255 for i in (1, 3, 5)] if len(v) == 7 else [int(x * 2, 16) / 255 for x in v[1:]]
        return sum(k * (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for k, x in zip((.2126, .7152, .0722), c))

    def contrast(a, b):
        x, y = sorted((light(page.js(f"getComputedStyle(document.documentElement).getPropertyValue('{v}').trim()")) for v in (a, b)), reverse=True)
        return (x + .05) / (y + .05)
    page.js(f"window.wasTheme = document.documentElement.dataset.theme; document.documentElement.dataset.theme = '{theme}'")
    try:
        assert contrast("--good-ink", "--good") >= 4.5 and all(contrast("--good", b) >= 4.5 for b in ("--panel", "--raise", "--hover"))
        for kind, d, sizes in (("jpeg", 0, {0: 4500, 0.5: 3000}), ("tiff", 0.1, {0: 60000, 0.1: 12345})):
            opened(page, kind, 100000 if kind == "tiff" else 5500, sizes)
            for on in (d, 0.5):                                                              # it stays when another one is chosen
                page.js(f"Compare.d = {on}; Compare.paint()")
                assert page.js("$$('#ladder .rec').map(e => [+e.closest('button').dataset.d, e.classList.contains('strong'), e.offsetParent !== null])") == [[d, kind == "jpeg", True]]
            for w, h in ((1440, 900), (1000, 640)):
                page.resize(w, h)
                for large in (False, True):
                    for lang in ("en", "pt"):
                        page.js(f"document.documentElement.classList.toggle('large', {json.dumps(large)}); language('{lang}'); Compare.d = {d}; Compare.paint()")
                        x = page.js("(() => { const m = $('#ladder .rec'), b = m.closest('button'), r = e => e.getBoundingClientRect(), s = r($('.s', b)), k = r(m), n = r($('.n > span', b)); return { tall: k.height, cut: m.scrollWidth - m.clientWidth, gap: s.left - k.right, after: k.left - n.right, edge: r(b).right - s.right, lines: Math.round(n.height / parseFloat(getComputedStyle(b).lineHeight)) }; })()")
                        assert abs(x["tall"] - 15 * (1.17 if large else 1)) < 0.6 and x["cut"] <= 0 and x["gap"] >= 0 and x["after"] >= 0 and x["edge"] >= 0 and x["lines"] == 1, (w, large, lang, x)
    finally:
        page.js("document.documentElement.dataset.theme = wasTheme; document.documentElement.classList.remove('large'); language('en')")
        page.resize(1440, 1100)


@pytest.mark.parametrize("large", [False, True])
@pytest.mark.parametrize("lang", ["en", "pt"])
def test_the_name_beside_the_mark_stays_on_one_line(page, lang, large):
    """"Sem perdas" broke in two on a notebook, at 1280 wide: beside the mark, a size and a scroll bar. At every width of the panel."""
    page.js(f"document.documentElement.classList.toggle('large', {json.dumps(large)}); language('{lang}')")
    try:
        for kind, d in (("jpeg", 0), ("tiff", 0.1), ("png", 0)):
            for kb in (4400, 999, 123 * 1024, 2.3 * 1024 ** 2):                              # 4.3 MB, 999 KB, 123 MB, 2.3 GB
                opened(page, kind, 9 * 1024 ** 2, {d: kb})
                page.js(f"Compare.d = {d}; Compare.paint()")
                for w in (960, 1000, 1080, 1081, 1100, 1101, 1280, 1300, 1301, 1440, 2200):
                    page.resize(w, 640)                                                      # low: the bar is there
                    x = page.js("(() => { const m = $('#ladder .rec'), b = m.closest('button'), r = e => e.getBoundingClientRect(), n = $('.n > span', b), v = $('#cmp-panel .scroll'); return "
                                "{ lines: Math.round(r(n).height / parseFloat(getComputedStyle(b).lineHeight)), after: r(m).left - r(n).right, gap: r($('.s', b)).left - r(m).right, edge: r(b).right - r($('.s', b)).right, bar: v.offsetWidth - v.clientWidth }; })()")
                    assert x["lines"] == 1 and min(x["after"], x["gap"], x["edge"]) >= 0 and x["bar"] > 0, (kind, kb, w, x)
    finally:
        page.js("document.documentElement.classList.remove('large'); language('en')")
        page.resize(1440, 1100)


@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("kind", ["tiff", "jpeg", "copy"])
def test_what_a_low_window_hides_is_said(page, kind, lang):
    """1920 x 1080 at 150 %: the verdict pushed "Work out all" and "Exact distance" out of sight, and nothing said so."""
    see = "(() => { const v = $('#cmp-panel .scroll').getBoundingClientRect(), on = s => { const e = $(s), r = e.getBoundingClientRect(); return !!e.offsetParent && r.top >= v.top - 1 && r.bottom <= v.bottom + 1; }; return [on('#all-steps'), on('#exact'), !!$('#below').offsetParent]; })()"
    frames = "new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(ok, 30))))"
    d = 0.1 if kind == "tiff" else 1
    page.js("window.was = { on: App.ahead.on }")
    try:
        opened(page, "tiff" if kind == "tiff" else "jpeg", 100000, {d: 19000})
        page.js(f"language('{lang}'); App.ahead.on = false; App.ahead.all = ''; Compare.d = {d}; $('#cmp-panel .scroll').scrollTop = 0")
        page.js("App.kinds = new Set(['tiff', 'jpeg'])")                                      # (the choice above it all is there)
        if kind == "copy":
            page.js("Compare.photo.copy = { long_side: 3072, sharpen: 'none' }; Compare.scope = 'copy'")
        hidden = 0
        for w, h in ((1280, 672), (1280, 640), (1000, 640), (960, 588), (1440, 1100)):
            page.resize(w, h)
            for score in (95, 85, 75, 40):                                                    # each verdict there is, with the link to the blind test
                page.js(f"Object.assign(Compare.results.get(Compare.key({d})), {{ score: {score}, full: true, worst: [[0, 0, {score}, 0, 0, 9, 9]] }}); Compare.paint()")
                page.js(frames)
                work, exact, says = page.js(see)
                assert work and exact != says, (w, h, score, exact, says)
                assert exact or (w, h) != (1440, 1100) and (kind == "copy" or (w, h) != (1280, 672)), (w, h, score)
                hidden += says
        assert hidden or kind == "jpeg"
        if kind == "copy":                                                                    # it leads there, and goes; and comes again
            page.resize(1280, 672)
            page.wait("$('#below').offsetParent")
            page.click("#below")
            page.wait("!$('#below').offsetParent", 5)
            assert page.js(see)[1:] == [True, False]
            page.js("$('#cmp-panel .scroll').scrollTop = 0")
            page.wait("$('#below').offsetParent", 5)
    finally:
        page.js("App.ahead.on = was.on; Compare.scope = 'photo'; language('en')")
        page.resize(1440, 1100)


def test_no_wait_is_promised_shorter_than_it_can_be(page):
    """"This takes some seconds" was 95 on a computer of two cores."""
    for lang, slow in (("en", "slow computer"), ("pt", "computador lento")):
        page.js(f"language('{lang}')")
        opened(page, "tiff", 100000, {0.1: 19000})
        page.js("Compare.d = 0.1; Object.assign(Compare.results.get(Compare.key(0.1)), { measuring: true, score: null }); Compare.paint()")
        assert slow in page.js("$('#verdict').textContent")
        assert not re.search(r"takes some seconds|[Ll]eva alguns segundos", page.js("t('v.measuring') + t('mk.making')"))
    page.js("language('en')")


def test_what_is_said_of_a_step_without_gain(page):
    opened(page, sizes=HIS)
    page.js("Compare.d = 0.5; Compare.paint()")
    say = page.js("$('#cost').innerText")
    assert "71% bigger than the original" in say and "without loss it is 4.4\u00a0MB" in say and "does not come back" in say
    assert page.js("$('#use').textContent") == "Keep the JPEG without loss"
    page.js("$('#cost .why button').click()")
    assert page.js("Compare.d") == 0
    page.js("$('#use').click()")
    assert page.js("[App.screen, Convert.task]") == ["convert", "pack"]
    opened(page, sizes=HIS)
    page.js("Compare.d = 2; Compare.paint()")
    assert page.js("$('#cost .why')") is None and page.js("$('#use').textContent") == "sRGB copies with 2"


def test_a_jpeg_that_cannot_be_packed(page):
    opened(page, sizes={**HIS, 0: 0})
    r = rows(page)
    assert r[0][0] == "Not for this JPEG" and [d for d, x in r.items() if x[1]] == [0.5] and r[0.5][0] == "Bigger than the JPEG"
    page.js("Compare.d = 1; Compare.paint()")
    assert page.js("[$('#use').disabled, $('#use').textContent]") == [True, "This JPEG stays as it is"]
    page.js("Compare.d = 0; Compare.paint()")
    assert "rare kind" in page.js("$('#verdict').innerText")


def test_a_jxl_is_held_against_itself(page):
    opened(page, "jxl", 1000, {0: 4000, 0.05: 1500, 0.1: 1000, 0.5: 800})
    page.js("Compare.d = 0.1; Compare.paint()")
    assert [d for d, x in rows(page).items() if x[1]] == [0, 0.05, 0.1]
    assert "a JXL already" in page.js("$('#cost').innerText") and page.js("$('#use').disabled")


def test_a_tiff_keeps_its_ladder(page):
    opened(page, "tiff", 100000, {0: 60000, 0.05: 16000, 0.1: 12000, 1: 2000})
    page.js("Compare.d = 0.1; Compare.paint()")
    r = rows(page)
    assert not any(x[1] for x in r.values()) and r[0.05][0] == "Extra-fine masters" and r[0.1][0] == "Masters, recommended" and page.js("$('#use').textContent") == "Convert with 0.1"


def test_above_two_the_loss_is_said_and_the_person_decides(page):
    opened(page, "tiff", 100000, {0: 60000, 5: 900, 10: 300})
    assert max(rows(page)) == 5
    for d, said in ((2, False), (2.5, True), (10, True)):
        page.js(f"Compare.d = {d}; Compare.paint()")
        assert page.js("[$('#use').disabled, $('#use').textContent, $('#use-note').hidden]") == [False, f"Convert with {d}", not said]
    assert page.js("$('#use-note').textContent") == "Above 2, artifacts become visible."
    page.js("Compare.d = 0.1; go('convert'); Convert.task = 'srgb'; Convert.touched = true; Convert.opts.srgb.format = 'jxl'; Convert.typing = false; Convert.opts.srgb.d = 0.5; Convert.render()")
    offered = page.js("[...$('#cv select').options].map(o => o.value)")
    assert offered == ["0", "0.05", "0.1", "0.3", "0.5", "0.7", "1", "2", "other"] and page.js("$('#cv .distance')") is None
    page.js("$('#cv select').value = 'other'; $('#cv select').dispatchEvent(new Event('change'))")
    for text, d in (("7,5", 7.5), ("99", 25), ("no", 25)):
        page.js(f"$('#cv .distance').value = '{text}'; $('#cv .distance').dispatchEvent(new Event('change'))")
        assert page.js("Convert.opts.srgb.d") == d
    assert "Above 2" in page.js("$('#cv').innerText") and page.js("$('#cv select').value") == "other"


def test_size_and_sharpening_are_one_set(page):
    page.js("if (window.realAsk) Compare.ask = realAsk; Compare.photo = null; Compare.scope = 'photo'; App.kinds = new Set(['jpeg']); go('compare'); Compare.open(App.photos.items[0].id)")
    page.wait("Compare.photo && !Compare.opening", 120)
    page.js("Compare.choose(0.5); Compare.setScope('copy')")
    page.wait("Compare.photo?.copy", 120)
    assert page.js("Compare.photo.copy.long_side") == 3072 and page.js("$('#resize .recipe-is')") is None
    assert "stays at 640" in page.js("$('#resize').innerText")
    page.js("$$('#resize .seg')[1].children[2].click()")                         # print, in Compare
    page.js("Convert.other = true; Compare.paint(); $('#resize .long').value = '400'; $('#resize .long').dispatchEvent(new Event('change'))")
    page.wait("Compare.photo?.copy?.long_side === 400 && Compare.photo.copy.sharpen === 'print' && Compare.photo.w === 400", 120)
    page.js("$('#use').click()")
    assert page.js("[Convert.task, Convert.opts.phone.long, Convert.opts.phone.sharpen, Convert.opts.phone.d, $('#cv .long').value]") == \
        ["phone", 400, "print", 0.5, "400"]
    page.js("$('#cv .recipe-use').click()")                                      # the phone's recipe, in Convert
    assert page.js("[Convert.opts.phone.long, Convert.opts.phone.sharpen, Convert.opts.phone.d]") == [3072, "screen", 1]
    assert page.js("$('#cv .recipe-is')?.textContent")
    page.js("go('compare')")
    page.wait("Compare.photo?.copy?.long_side === 3072 && Compare.photo.copy.sharpen === 'screen'", 120)


def test_hold_can_show_the_copy_without_sharpening(page):
    page.js("if (window.realAsk) Compare.ask = realAsk; go('compare'); if (Compare.scope !== 'copy') Compare.setScope('copy')")
    page.wait("Compare.photo?.copy?.sharpen === 'screen' && Compare.r?.full", 120)
    page.js("$('#resize .bare input').click()")
    page.wait("Compare.bare && Compare.view.shown.endsWith('|n')", 120)
    page.js("Compare.view.hold(true)")
    assert page.js("$('#badge b').textContent") == "Not sharpened"
    page.js("Compare.view.hold(false); Compare.mode('diff')")                     # the difference stays that of the distance
    page.wait("!Compare.view.shown.endsWith('|n')", 60)
    page.js("Compare.mode('hold'); Compare.setBare(false)")
    page.wait("!Compare.view.shown.endsWith('|n')", 60)
    page.js("Compare.view.hold(true)")
    assert page.js("$('#badge b').textContent") == "Original"
    page.js("Compare.view.hold(false)")


# --- what is said at the end of a run of Today: every word, for every kind of run -------------------------

STEPS = [("MASTERS", ""), ("JPEG", "jpeg_sem_tiff.py"), ("SRGB", ""), ("MOBILE", ""), ("JPEG_MOBILE", "jpeg_sem_tiff.py")]
KINDS = {"all": 5, "one": 1, "up to": 3}                      # one: only JPEG
FULL = {"todo": 3, "over": 1, "same": 9, "corrupt": 0, "err": 0}


def ending(word, kind, how=""):
    """A routine as the server tells it (routine.py public()), ended with this word."""
    names = STEPS[1:2] if kind == "one" else STEPS[:KINDS[kind]]
    steps = [{"name": n, "first": f, "state": "good", "result": {"state": "ok", "say": "good", "total": FULL, "spent": 60, "said": [], "left_out": []}} for n, f in names]
    r = {"word": word, "whole": kind == "all", "steps": steps, "i": len(steps) - 1, "at": 1_800_000_000, "spent": 600, "gaps": [], "over": None, "killed": False,
         "covers": [] if kind == "one" else ["2024", "2025"], "others": [n for n, _ in STEPS if n not in [s["name"] for s in steps]] if kind != "all" else []}
    jpeg, end = next(s for s in steps if s["name"] == "JPEG"), steps[-1]

    def become(s, say, total=None, **more):
        s["state"], s["result"] = say, {**s["result"], "say": say, "state": say, "total": total, **more}

    def never(some):
        for s in some:
            s["state"], s["result"] = "waiting", None
    if word == "left":
        become(jpeg, "left", FULL, state="ok")
    if word == "look":
        become(end, "look", {**FULL, "err": {"": 2, "one": 1, "unnamed": 0}[how]}, state="ok")
    if word == "part":
        become(end, "part", FULL, state="partly", left_out=[{"n": 2, "src": "E:\\2025", "state": "killed"}])
    if word == "gaps":
        r["gaps"] = [{"from": "MASTERS", "to": "SRGB", "names": ["2027"]}]
    if word == "refused":
        become(jpeg, "failed" if how == "failed" else "first_failed")
        if how == "two":
            become(steps[0], "refused")
    if word == "cut":
        become(jpeg, "cut")
        never(steps[steps.index(jpeg) + 1:])
    if word == "stopped":
        if how in ("", "now"):
            become(jpeg, "stopped", FULL if not how else None)
            never(steps[steps.index(jpeg) + 1:])
            r["killed"] = how == "now"
        else:
            never(steps if how == "before" else steps[1:])
    if word == "over":
        never(steps if how == "start" else steps[1:])
        r["over"] = {"key": "over.never", "step": steps[0]["name"]} if how == "start" else {"key": "over.full", "what": "D:", "replaced": how and int(how)}
    return r


ONLY = {"one": ("This was only JPEG. The other steps were not touched: MASTERS, SRGB, MOBILE, and JPEG_MOBILE.", "Foi só JPEG. As outras etapas não foram tocadas: MASTERS, SRGB, MOBILE e JPEG_MOBILE."),
        "up to": ("This was only MASTERS, JPEG, and SRGB. The other steps were not touched: MOBILE and JPEG_MOBILE.", "Foi só MASTERS, JPEG e SRGB. As outras etapas não foram tocadas: MOBILE e JPEG_MOBILE."), "all": ("", "")}
SAME = {                                                      # the same for every kind of run
    ("look", ""): ("Done. 2 photos need a look.", "Pronto. 2 fotos precisam de um olhar."),
    ("look", "one"): ("Done. 1 photo needs a look.", "Pronto. 1 foto precisa de um olhar."),
    ("look", "unnamed"): ("Done, but something needs a look.", "Pronto, mas algo precisa de um olhar."),
    ("gaps", ""): ("Done, but the folder lists don't match, so not every folder went all the way.", "Pronto, mas as listas de pastas não combinam, então nem toda pasta foi até o fim."),
    ("part", ""): ("Not everything was done.", "Nem tudo foi feito."),
    ("refused", ""): ("JPEG did not run.", "JPEG não rodou."),
    ("refused", "failed"): ("JPEG ended with an error and gave no numbers.", "JPEG terminou com erro e não deu números."),
    ("cut", ""): ("JPEG was cut short: JXL Photo ended by itself. No photo is half made. The next run does the rest.", "JPEG foi interrompido: o JXL Photo terminou sozinho. Nenhuma foto ficou pela metade. A próxima vez faz o resto."),
    ("stopped", ""): ("Stopped in JPEG. Everything finished is in its place. The next run does the rest.", "Parado em JPEG. O que ficou pronto está no lugar. A próxima vez faz o resto."),
    ("stopped", "now"): ("Stopped at once in JPEG. Photos that were not in their folder yet are made again next time. No photo is half made.", "Parado na hora em JPEG. Fotos que ainda não estavam na pasta são refeitas da próxima vez. Nenhuma ficou pela metade."),
    ("stopped", "before"): ("Stopped before anything began.", "Parado antes de começar."),
    ("over", "start"): ("Not started.", "Não começou."),
    ("over", ""): ("Not everything was done.", "Nem tudo foi feito."),
}
CELLS = {**{(w, how, k): v for (w, how), v in SAME.items() for k in KINDS},
         ("good", "", "all"): ("Everything that was there at {h} is up to date: 2024 and 2025", "Tudo o que estava lá às {h} está em dia: 2024 e 2025"),
         ("good", "", "one"): ("JPEG: everything that was there at {h} is up to date: the photos jpeg_sem_tiff.py chose", "JPEG: tudo o que estava lá às {h} está em dia: as fotos que o jpeg_sem_tiff.py escolheu"),
         ("good", "", "up to"): ("MASTERS, JPEG, and SRGB: everything that was there at {h} is up to date: 2024 and 2025", "MASTERS, JPEG e SRGB: tudo o que estava lá às {h} está em dia: 2024 e 2025"),
         ("left", "", "all"): ("Everything that was there at {h} is up to date, 2024 and 2025, but for the photos jpeg_sem_tiff.py left out. They are named below.",
                               "Tudo o que estava lá às {h} está em dia, 2024 e 2025, fora as fotos que o jpeg_sem_tiff.py deixou de fora. Elas estão citadas abaixo."),
         ("left", "", "one"): ("JPEG: everything that was there at {h} is up to date, but for the photos jpeg_sem_tiff.py left out. They are named below.",
                               "JPEG: tudo o que estava lá às {h} está em dia, fora as fotos que o jpeg_sem_tiff.py deixou de fora. Elas estão citadas abaixo."),
         ("left", "", "up to"): ("MASTERS, JPEG, and SRGB: everything that was there at {h} is up to date, but for the photos jpeg_sem_tiff.py left out. They are named below.",
                                 "MASTERS, JPEG e SRGB: tudo o que estava lá às {h} está em dia, fora as fotos que o jpeg_sem_tiff.py deixou de fora. Elas estão citadas abaixo."),
         **{("refused", "two", k): ("MASTERS and JPEG did not run.", "MASTERS e JPEG não rodaram.") for k in ("all", "up to")},
         **{("stopped", "between", k): ("Stopped before JPEG. Everything finished is in its place. The next run does the rest.", "Parado antes de JPEG. O que ficou pronto está no lugar. A próxima vez faz o resto.") for k in ("all", "up to")}}


def ended(s, r, lang):
    s.js(f"language('{lang}')")
    try:
        return s.js("(() => { const b = document.createElement('div'); Go.ended(b, %s); return [$('h2', b).textContent, $('#end-others', b)?.textContent || '', !!$('h2 .tick', b), b.textContent]; })()" % json.dumps(r))
    finally:
        s.js("language('en')")


def test_every_word_has_its_cells():
    from gui import routine
    words = set(re.findall(r'"(\w+)"', inspect.getsource(routine.Routine.word).split('"""')[2])) & {w for w, _, _ in CELLS}
    assert words == {"good", "left", "gaps", "look", "part", "refused", "cut", "stopped", "over"}
    assert {(w, k) for w, _, k in CELLS} == {(w, k) for w in words for k in KINDS}


@pytest.mark.parametrize("word,how,kind", sorted(CELLS))
def test_the_end_of_a_run_says_what_ran(page, word, how, kind):
    r = ending(word, kind, how)
    begun = (word, how) not in (("stopped", "before"), ("over", "start"))
    for n, lang in enumerate(("en", "pt")):
        h = page.js(f"language('{lang}'), new Date({r['at']} * 1000).toLocaleTimeString(locale(), {{ hour: 'numeric', minute: '2-digit' }})")
        title, others, ticked, _ = ended(page, r, lang)
        assert title == CELLS[word, how, kind][n].replace("{h}", h)
        assert others == (ONLY[kind][n] if begun else "")
        assert ticked == (word == "good")


def test_a_full_disk_says_only_what_is_known(page):
    for how, text in (("", ""), ("0", "The older JXLs stay as they were."), ("1", "1 older JXL had been replaced"), ("4", "4 older JXLs had been replaced")):
        r = ending("over", "all", how)
        if not how:
            r["over"]["replaced"] = None
        said = ended(page, r, "en")[3]
        assert "D: is full. Make room" in said and text in said and ("older JXLs stay" in said) == (how == "0")
    assert "ficaram como estavam" not in page.js("Go.over({key: 'over.full', what: 'D:'}, true)")          # a note of an older version


def preset(name, **more):
    return {"name": name, "why": [], "asks": "", "counted": 1, "again": False, "uncounted": False, "changes": [], "after": [], "first": "", "of": "x", "pace": None, "tag": False, "swaps": {"n": 0, "of": 0, "seen": False}, **more}


def asked(s, p, r):
    """The question before a run of one step."""
    return s.js("(() => { const old = Today.s, b = document.createElement('div'); Today.s = { results: { MASTERS: %s }, gaps: [], steps: ['MASTERS'], presets: [%s] };"
                " try { Go.early = false; Go.question(b, Today.s.presets); return [b.textContent, !!$('#go-start', b), !!$('#look-first', b)]; } finally { Today.s = old; } })()" % (json.dumps(r), json.dumps(p)))


def test_no_numbers_are_not_nothing_in_the_question(page):
    at = 1_800_000_000
    count = {"at": at, "ran": False, "say": "good", "total": {**FULL, "todo": 0, "over": 0}, "changed": False, "stale": False, "spent": 5, "left_out": []}
    text, start, look = asked(page, preset("MASTERS"), count)
    assert "nothing to make, counted" in text and start and not look
    for changed in (True, False):
        text, start, look = asked(page, preset("MASTERS", uncounted=True), {**count, "say": "refused", "total": None, "changed": changed})
        assert "could not be counted" in text and "nothing to make" not in text and not start and look
    text, start, look = asked(page, preset("MASTERS", uncounted=True), {**count, "say": "part"})
    assert "not everything was counted" in text and "nothing to make" not in text and not start


def test_stop_now_needs_a_press_of_its_own(page):
    page.js("""window.sent = []; window.realFetch ??= window.fetch; window.fetch = async (u, o) => { if (!u.endsWith('/routine')) return realFetch(u, o); sent.push(JSON.parse(o.body).do);
        return new Response(JSON.stringify(Today.s), { headers: { 'Content-Type': 'application/json' } }); };
        window.box = document.createElement('div'); document.body.append(box); Go.stopSeen = 0;
        window.stop = on => box.replaceChildren(...Go.stops('go-stop', 'routine', on, false).filter(Boolean)); stop(false)""")
    try:
        page.js("$('#go-stop', box).click(); $('#go-stop', box).click()")
        page.wait("sent.length === 2")
        assert page.js("sent") == ["stop", "stop"] and page.js("$('#go-stop-now', box)") is None        # two presses of the one button: the server takes them for one
        page.js("stop(true); $('#go-stop', box).click(); $('#go-stop-now', box).click()")
        assert page.js("[$('#go-stop', box).disabled, $('#go-stop-now', box).disabled, sent.length]") == [True, True, 2]
        page.js("new Promise(r => setTimeout(r, 1000)).then(() => { stop(true); $('#go-stop-now', box).click(); })")
        page.wait("sent.length === 3")
        assert page.js("sent.at(-1)") == "stop_now"
    finally:
        page.js("window.fetch = realFetch; box.remove(); Go.stopSeen = 0")


# --- Compare offers nothing that Convert then does not do --------------------------------------------------------

def test_what_convert_would_leave_alone_is_not_offered(page):
    opened(page, "jxl", 1000, {0.5: 900, 1: 500})
    item = "Object.defineProperty(Compare, 'item', { configurable: true, get: () => ({ id: 'x', kind: 'jxl', name: 'a.jxl' }) });"
    page.js(f"window.realItem ??= Object.getOwnPropertyDescriptor(Compare, 'item'); {item} Compare.d = 1; Compare.paint()")
    try:
        assert page.js("[$('#use').disabled, $('#use').textContent]") == [False, "sRGB copies with 1"]
        page.js("Compare.results.get(Compare.key(0.5)).kept = 'already lossy at d=0.5 (requested d=0.5)'; Compare.d = 0.5; Compare.paint()")
        assert page.js("[$('#use').disabled, $('#use').textContent]") == [True, "Convert leaves this file as it is"]
        assert "Its notes say it was saved at distance 0.5" in page.js("$('#cost').innerText")
        page.js("Compare.d = 0.7; Compare.paint()")                                   # nobody knows yet
        assert page.js("$('#use').disabled")
    finally:
        page.js("Object.defineProperty(Compare, 'item', realItem); Compare.d = 1; Compare.paint()")


# --- what a file has to tell --------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def kinds(tmp_path_factory):
    """One photo of each kind that is treated in its own way."""
    import imagecodecs
    import tifffile

    from gui import engine
    d = tmp_path_factory.mktemp("kinds")
    a = np.random.default_rng(2).integers(9000, 16000, (240, 320, 3), np.uint16)
    tifffile.imwrite(d / "plain.tif", a, photometric="rgb", software="Capture One")
    tifffile.imwrite(d / "eight.tif", (a >> 8).astype(np.uint8), photometric="rgb", software="Capture One")
    tifffile.imwrite(d / "film.tif", a, photometric="rgb", software="SilverFast 8")
    s = engine.Serve(engine.ENCODER, engine.encoder_opts(0.3, 4))
    try:
        s.job(d / "plain.tif", d)
    finally:
        s.close()
    (d / "bare.jxl").write_bytes(imagecodecs.jpegxl_encode(a, lossless=True))
    return d


@measures
def test_only_a_jxl_has_a_fold_to_open(kinds, tmp_path):
    look = "[$('#cmp-card').hidden, $('#cost .treat')?.textContent || '', $('#verdict').textContent]"
    opened_ = "Compare.photo && !Compare.opening && Compare.item.name === '%s'"
    with drive.Session([kinds], data=tmp_path / "data", size=(1440, 1100)) as s:
        s.js("language('en'); App.state.settings.hinted = true")
        s.wait("App.photos?.done", 120)
        for name, says in (("plain.tif", ""), ("eight.tif", "An 8-bit TIFF: up to 0.1, Convert makes a lossless master of it."),
                           ("film.tif", "A film scan: Convert makes a lossless master of it, whatever the distance.")):
            s.js(f"Compare.d = 0.1; Compare.open(App.photos.items.find(i => i.name === '{name}').id)")
            s.wait(opened_ % name, 120)
            hidden, note, _ = s.js(look)                       # there with the photo: nothing waits for it
            assert hidden and note == says, name
            s.wait("Compare.r?.score != null || Compare.r?.unmeasured", 180)
            assert not s.js("Compare.r.unmeasured"), name
            verdict = s.js(look)[2]
            assert "8-bit" not in verdict and "film scan" not in verdict               # said once
        for name, says in (("plain.jxl", ("A master, made by JXL Photo from its original", "Distance 0.3", "The picture data is as it was written.")), ("bare.jxl", ("It carries no notes from JXL Photo",))):
            s.js(f"Compare.open(App.photos.items.find(i => i.name === '{name}').id)")
            s.wait(opened_ % name, 120)
            assert s.js(look)[:2] == [False, ""] and s.js("$('#cmp-card summary').textContent") == "How this JXL was made"
            s.js("$('#cmp-card').open = true")
            s.wait("$('#cmp-card .card') && !$('#cmp-card .busy')", 60)
            assert all(x in s.js("$('#cmp-card').textContent") for x in says) and "Its notes" not in s.js("$('#cmp-card').textContent")
        assert not [x for x in s.log if "409" not in x], s.log


def test_above_the_border_nothing_is_called_a_master(page):
    """Convert, its end, the bar at the bottom, History, Compare's card, Sync and the lists: a JXL of a TIFF above 0.3 is a copy."""
    for lang, master, copy in (("en", "Masters to keep", "JXL copies"), ("pt", "Masters para guardar", "Cópias em JXL")):
        page.js(f"language('{lang}')")
        name = lambda **r: page.js(f"[taskName({json.dumps(r)}), History.name({json.dumps({**r, 'kind': 'convert'})})]")
        assert name(task="masters", above_any=True) == [copy] * 2 and name(task="masters", above_any=False) == [master] * 2 == name(task="masters") and name(task="phone", above_any=False)[0] != copy
        card = lambda d, chain: page.js(f"Card.says({{id: 'x'}}, {{chain: {json.dumps(chain)}, distance: {json.dumps(d)}, ours: true, generations: 0, before: 0, state: 'ok'}})[0].textContent")
        assert ["master," in card(d, c) for d, c in ((0, []), (0.1, [0.1]), (None, []), (0.2, [0.2]), (0.3, [0.3]), (0.31, [0.31]), (0.05, [1, 0.05]))] == [True, True, True, True, True, False, False]
        says = lambda d: page.js(f"Today.what({{origin: 'tiff', dest: 'jxl', distance: {d}, rows: [{{}}]}})")
        assert "master" in says(0.1) and "master" in says(0.3) and "master" not in says(0.5) and "master" in says(0)
    page.js("language('en')")


def test_the_card_tells_notes_as_notes_where_nothing_proves_them(page):
    """Another program can compress a JXL again and keep every note."""
    notes = {"unread": False, "jpeg": False, "distance": 0.7, "effort": 7, "chain": [0.1, 0.7], "generations": 2, "before": 0, "copy": "", "origin": "tiff16", "ours": True, "scan": "", "page": False}
    steps = {"en": ["A copy, made by JXL Photo from its original: above distance 0.3 it is not a master.", "Distance 0.7, effort 7.", "Compressed with loss 2 times (0.1 → 0.7)", "The first original was a TIFF."],
             "pt": ["Uma cópia, feita pelo JXL Photo a partir do original: acima da distância 0,3 não é um master.", "Distância 0,7, esforço 7.", "Comprimido com perdas 2 vezes (0,1 → 0,7)", "O primeiro original era um TIFF."]}
    first = {("en", "bad"): "The picture in this file is not the one JXL Photo wrote: another program changed it, or it is damaged. Its notes still say:", ("pt", "bad"): "A imagem neste arquivo não é a que o JXL Photo gravou: outro programa a mudou, ou ela está danificada. As anotações ainda dizem:",
             ("en", "none"): "Its notes say this, and nothing in the file confirms it:", ("pt", "none"): "As anotações dizem isto, e nada no arquivo confirma:",
             ("en", "unread"): "Its notes say this; the file could not be read whole to check it:", ("pt", "unread"): "As anotações dizem isto; não deu para ler o arquivo inteiro para conferir:"}
    page.js("App.kinds = new Set(['jpeg'])")                 # (what is there, whatever a test before made up)
    says = lambda **more: page.js(f"Card.says({{id: 'x'}}, {json.dumps({**notes, **more})}).map(e => e.textContent)")
    try:
        for lang in ("en", "pt"):
            page.js(f"language('{lang}')")
            assert says(state="ok") == steps[lang] + [{"en": "The picture data is as it was written.", "pt": "Os dados da imagem estão como foram gravados."}[lang]]
            for state in ("bad", "none", "unread"):
                assert says(state=state) == [first[lang, state]] + steps[lang]
            # A file of another program without notes, and one with a whole JPEG: as they were.
            none = dict(distance=None, effort=None, chain=[], generations=0, origin="", ours=False)
            assert says(state="none", **none) == [{"en": "It carries no notes from JXL Photo: made by another program, or its notes were removed.", "pt": "Não traz anotações do JXL Photo: foi feito por outro programa, ou as anotações foram retiradas."}[lang]]
            assert says(state="none", jpeg=True)[0] == {"en": "A JPEG packed without loss.", "pt": "Um JPEG empacotado sem perdas."}[lang]
            # Why Convert leaves a photo alone: the scripts go by the note, so the sentence names it.
            why = [page.js(f"whyKept({json.dumps(s)})") for s in ("source is already lossy at d=0.125; d=0.1 is a HIGHER quality it cannot recover", "same distance d=0.5: re-encoding buys nothing", "it already carries 2 lossy generations")]
            assert why == {"en": ["Its notes say it was saved at distance 0.125. A lower or equal distance can't bring quality back.", "Its notes say it was saved at distance 0.5. A lower or equal distance can't bring quality back.", "Its notes say it was compressed more than once. Once more would only lose quality."],
                           "pt": ["As anotações dizem que ela foi salva na distância 0,125. Uma distância igual ou menor não traz a qualidade de volta.", "As anotações dizem que ela foi salva na distância 0,5. Uma distância igual ou menor não traz a qualidade de volta.", "As anotações dizem que ela já foi comprimida mais de uma vez. Mais uma só perderia qualidade."]}[lang]
    finally:
        page.js("language('en')")


@pytest.mark.parametrize("name,heading,note", [("plain.tif", "", ""), ("eight.tif", "", "An 8-bit TIFF"), ("film.tif", "", "1 TIFF is a film scan"),
                                               ("plain.jxl", "How this JXL was made", "")])
def test_one_photo_dropped_alone(kinds, tmp_path, name, heading, note):
    with drive.Session([kinds / name], data=tmp_path / "data") as s:
        s.js("language('en'); go('photos')")
        s.wait("App.photos?.done && $('#found .big')", 120)
        time.sleep(0.3)
        head, notes = s.js("[$('#found .one h2')?.textContent || '', $$('#found > .scroll > .note').map(n => n.textContent).join(' ')]")
        assert head == heading and (note in notes if note else not notes), (head, notes)


@pytest.mark.parametrize("settings", [{}, {"SCAN_DISTANCE": 0.1}])
@pytest.mark.parametrize("guessed", [False, True])
def test_photos_compare_and_convert_say_what_a_scan_really_gets(tmp_path, settings, guessed):
    """The settings file of the user's own jxl-photo is read by the encoder that Convert starts, so all sentences go by it."""
    import tifffile
    d, f, a = tmp_path / "in", tmp_path / "settings.json", np.random.default_rng(2).integers(9000, 16000, (240, 320, 3), np.uint16)
    d.mkdir()
    for n, sw in (("a_scan.tif", "SilverFast 8"), ("b_scan.tif", False if guessed else "VueScan 9"), ("c_plain.tif", "Capture One")):
        tifffile.imwrite(d / n, a, photometric="rgb", software=sw, metadata=None)
    f.write_text(json.dumps({"jxl_tiff_encoder": settings}), "utf-8")
    at, own_en, own_pt = settings.get("SCAN_DISTANCE", 0), " as your JXL Photo settings say.", " como dizem as suas configurações do JXL Photo."
    says = {"en": (["2 TIFFs are film scans", "2 TIFFs are treated as film scans"][guessed] + [". As masters they are always kept lossless.", ". Their JXLs are made at distance 0.1," + own_en][bool(at)],
                   ["A film scan", "Treated as a film scan"][guessed] + [": Convert makes a lossless master of it, whatever the distance.", ": Convert makes its JXL at distance 0.1," + own_en][bool(at)],
                   ["2 film scans (TIFF)", "2 TIFFs treated as film scans"][guessed] + [" are kept lossless.", " are made at distance 0.1," + own_en][bool(at)],
                   ["Convert without loss", "Convert with 0.1"][bool(at)]),
            "pt": (["2 TIFFs são digitalizações de filme", "2 TIFFs são tratados como scans de filme"][guessed] + [". Como masters, ficam sempre sem perdas.", ". Os JXLs deles ficam na distância 0,1," + own_pt][bool(at)],
                   ["É uma digitalização de filme", "É tratado como scan de filme"][guessed] + [": o Converter faz um master sem perdas, seja qual for a distância.", ": o Converter faz o JXL na distância 0,1," + own_pt][bool(at)],
                   ["2 digitalizações de filme (TIFF)", "2 TIFFs tratados como scans de filme"][guessed] + [" ficam sem perdas.", " ficam na distância 0,1," + own_pt][bool(at)],
                   ["Converter sem perdas", "Converter com 0,1"][bool(at)])}
    with drive.Session([d], data=tmp_path / "data", env={"JXLPHOTO_SETTINGS": str(f)}) as s:
        s.js("App.state.settings.hinted = true")
        s.wait("App.photos?.done", 120)
        s.wait("App.about", 60)
        s.js("Compare.d = 0.3; Compare.open(App.photos.items.find(i => i.name === 'b_scan.tif').id)")
        s.wait("Compare.photo && !Compare.opening", 120)
        for lang in ("en", "pt"):
            photos, compare_, convert_, button = says[lang]
            s.js(f"language('{lang}'); go('photos')")
            assert photos in s.js("$$('#found .note').map(n => n.textContent)")
            s.js("go('compare'); Compare.paint()")
            assert s.js("[$('#cost .treat').textContent, $('#use').textContent]") == [compare_, button]
            # Without loss chosen: told only where the scans do not follow it.
            for run, told in ((0.3, True), (0, bool(at)), (0.1, not at)):
                s.js(f"Convert.task = 'masters'; Convert.touched = true; go('convert'); Convert.set('d', {run})")
                s.wait(f"Convert.plan?.task === 'masters' && Convert.plan.opts.d === {run} && !Convert.waiting && $('#cv-go') && !$('#cv-go').disabled", 60)
                assert (convert_ in s.js("$$('#cv-panel .says p').map(p => p.textContent)")) == told, (lang, run)
            for d_ in (0, 0.1, None):
                assert s.js(f"(() => {{ App.about.scan_distance = {json.dumps(d_)}; return scanSays('says.looking', {{ d: App.about.scan_distance }}); }})()") == {
                    ("en", 0): "Which of them are film scans is still being found out: those stay lossless.", ("en", 0.1): "Which of them are film scans is still being found out: those are made at distance 0.1," + own_en, ("en", None): "Which of them are film scans is still being found out.",
                    ("pt", 0): "Ainda se procura quais delas são digitalizações de filme: essas ficam sem perdas.", ("pt", 0.1): "Ainda se procura quais delas são digitalizações de filme: essas ficam na distância 0,1," + own_pt, ("pt", None): "Ainda se procura quais delas são digitalizações de filme."}[lang, d_]
        # The twelve hardest places: a sentence for those among them, and why one was chosen.
        s.js("language('en')")
        tile = lambda n, d_: f"{{treat: 'scan', guess: {json.dumps(guessed and n == 1)}, scan_d: {json.dumps(d_)}}}"
        for d_, end in ((0, ": as masters they stay lossless, whatever the distance."), (0.1, ": their JXLs are made at distance 0.1," + own_en), (None, ".")):
            assert s.js(f"scanSays('sheet.scans', scansOf([{tile(0, d_)}, {tile(1, d_)}, {{treat: ''}}]))") == ["2 TIFFs are film scans", "2 TIFFs are treated as film scans"][guessed] + end
        assert s.js(f"Sheet.about({{why: 'scan', guess: {json.dumps(guessed)}, name: 'x'}})") == ["film scan", "film scan?"][guessed]
        assert not [x for x in s.log if "409" not in x], s.log


def test_the_scan_the_encoder_knows_has_its_word(kinds, tmp_path):
    """From the files themselves: the scanner's program is in one of them."""
    with drive.Session([kinds], data=tmp_path / "data") as s:
        s.js("language('en'); go('photos')")
        s.wait("App.photos?.done", 120)
        assert dict(s.js("$$('#grid .cell[data-id]').filter(c => $('.tag', c).textContent === 'TIFF').map(c => [$('.name', c).textContent, $('.stored', c)?.textContent || $('.bits', c).textContent])")) == \
            {"plain.tif": "16-bit", "eight.tif": "8-bit", "film.tif": "film scan  16-bit"}


def test_the_size_without_loss_comes_later(page):
    """Nothing is said by silence: the step that is made last of all says so until it has its size."""
    page.js("App.ahead = {...App.ahead, on: true, all: ''}; Compare.about = { get() {}, set() {}, clear() {} }")      # (no estimate: one of the page's own photo may still come)
    said = lambda: page.js("[$('#ladder button .s').textContent, $('#ladder button .s').classList.contains('later')]")      # (0 stands first)
    for lang, word in (("en", "later"), ("pt", "depois")):
        page.js("App.kinds = new Set(['jpeg'])")             # (what is there, whatever a test before made up)
        page.js(f"language('{lang}')")
        opened(page, "tiff", 5500, {0.1: 900})
        page.js("Compare.d = 0.1; Compare.paint()")
        assert said() == [word, True]
    page.js("App.kinds = new Set(['jpeg']); language('en')")
    opened(page, "tiff", 5500, {0.1: 900})
    page.js("Compare.d = 0; Compare.paint()")
    assert said() == ["", False]                              # it is being made: the bar moves
    page.js("Compare.d = 0.1; Compare.results.set(Compare.key(0), {d: 0, e: Compare.e, state: 'error', size: 0, parts: []}); Compare.paint()")
    assert said() == ["–", False]
    page.js("Compare.results.set(Compare.key(0), {d: 0, e: Compare.e, state: 'done', size: 2048, parts: []}); Compare.paint()")
    assert said()[0].startswith("2") and not said()[1]
    page.js("App.ahead = {...App.ahead, on: false}; Compare.results.delete(Compare.key(0)); Compare.paint()")
    assert said() == ["", False]                              # a small computer makes nothing ahead: no promise
    page.js("App.ahead = {...App.ahead, on: true}; Compare.about = new Map(); Compare.paint()")


def test_the_worst_part_and_the_verdict_say_one_number(page):
    opened(page, "tiff", 5500, {0.1: 900})
    page.js("Compare.d = 0.1; Object.assign(Compare.r, {full: true, score: 89.4, worst: [[9, 9, 89.4, 'dark'], [99, 99, 91.2, 'fine']]}); Compare.worst = 0; Compare.paint()")
    assert "89" in page.js("$('#verdict').textContent") and page.js("$('#worst-go').textContent") == "Worst part 1 of 2 · 89"


# --- photos at a time ------------------------------------------------------------------------------------------------

def test_fewer_at_a_time_than_asked_is_said(page):
    """While it runs beside the choice (tests/test_gui_pace_page.py), and at its end."""
    fake = {"state": "done", "task": "masters", "folder": "E:/x", "active": [], "last": [], "total": 9, "done": 0, "progress": 0, "in": 0, "out": 0, "need": 0, "ok": 0,
            "lanes": 8, "asked": 16, "left": None, "rate": None, "at": "", "opts": {}, "spent": 1, "failed_n": 0, "kept_n": 0, "skipped_n": 0}
    page.js("App.kinds = new Set(['jpeg']); go('convert')")
    try:
        for lanes, asked, says in ((8, 16, "8 photos at a time, not 16: the free memory holds no more."), (1, 16, "One photo at a time, not 16"), (16, 16, "")):
            page.js("Convert.run = %s; Convert.showSetup = false; $('#cv').className = ''; Convert.render()" % json.dumps({**fake, "lanes": lanes, "asked": asked}))
            said = page.js("$('#cv').textContent")
            assert says in said and ("free memory" in said) == bool(says)
    finally:
        page.js("Convert.run = null; Convert.showSetup = true; Convert.render()")


# --- History ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("does,en,pt,parts", [
    (["nothing"] * 5, "Good to know about 5 photos; nothing to do", "Bom saber de 5 fotos; nada a fazer", 0),
    (["nothing"], "Good to know about 1 photo; nothing to do", "Bom saber de 1 foto; nada a fazer", 0),
    (["look", "nothing", "nothing"], "1 photo needs a look", "1 foto precisa de um olhar", 2),
    (["again", "look"], "2 photos need a look", "2 fotos precisam de um olhar", 2)])
def test_the_title_of_history_asks_for_no_look_where_nothing_is_to_be_done(page, lang, does, en, pt, parts):
    wait = [{"run": "a", "n": n, "at": 1, "do": d, "name": f"{n}.png", "folder": "E:/x", "why": "", "class": "metadata_left_out" if d == "nothing" else "damaged", "task": "masters", "kind": "convert", "state": "failed"} for n, d in enumerate(does)]
    m = {"runs": [{"id": "a", "kind": "convert", "task": "masters", "at": 1, "ok": 5, "failed": 0, "notes": len(wait), "spent": 9, "folder": "E:/x", "state": "done"}], "wait": wait, "wait_n": len(wait), "calm_n": does.count("nothing"), "open": []}
    page.js(f"language('{lang}'); window.wasPast ??= History.m; go('history'); History.set({json.dumps(m)})")
    try:
        assert page.js("$('#hs section.wait h2').textContent") == (en if lang == "en" else pt)
        assert page.js("$$('#hs section.wait h3').length") == parts and page.js("$$('#hs section.wait li').length") == len(wait)
    finally:
        page.js("History.set(wasPast); language('en'); go('compare')")


# --- the ladder ------------------------------------------------------------------------------------------------------

LADDER = [0, 0.05, 0.1, 0.3, 0.5, 0.7, 1, 2, 5]


def test_the_steps_are_the_same_on_both_sides(page):
    from gui import compare
    assert page.js("STOPS") == sorted(compare.STOPS) == LADDER and page.js("REDUCED") == sorted(compare.REDUCED) == REDUCED
    assert page.js("OF_JPEG") == sorted(compare.OF_JPEG) == OF_JPEG and compare.OF_JPEG[:2] == (0.5, 1.0)
    assert page.js(f"{LADDER + REDUCED}.flatMap(d => ['d.' + d, 'd.' + d + '.m']).filter(k => !App.words[k])") == []
    assert compare.STOPS[:4] == (0.1, 0.5, 0.7, 1.0)                                  # made ahead first
    for kind, many in (("tiff", [5]), ("jpeg", [5, 10, 15])):
        opened(page, kind, 100000, {0: 60000})
        page.js("Compare.paint()")
        assert page.js("$$('#ladder button').filter(b => b.dataset.tip === 'tip.artifacts').map(b => +b.dataset.d)") == many
    assert page.js("Object.keys(App.words).filter(k => /^d\\.(0\\.2|3)(\\.|$)/.test(k))") == []



def test_near_master_is_a_word_for_tiffs_only(page):
    """Above 0.1 no archive that stands for its TIFF is promised; and a JPEG, a JXL or a copy never becomes a master."""
    for kind, name in (("tiff", "Near master"), ("png", "Near master"), ("jxl", "Close")):
        opened(page, kind, 100000, {0: 60000, 0.3: 9000})
        assert rows(page)[0.3][0] == name, kind
    page.js("App.kinds = new Set(['tiff']); Convert.touched = true; Convert.typing = false; Convert.task = 'masters'; Convert.opts.masters.d = 0.3; go('convert'); Convert.render()")
    assert "Near master" in page.js("$('#cv select').selectedOptions[0].textContent") and "Good for an archive" not in page.js("$('#cv').innerText")
    page.js("Convert.task = 'srgb'; Object.assign(Convert.opts.srgb, {format: 'jxl', d: 0.3}); Convert.render()")
    assert "Close" in page.js("$('#cv select').selectedOptions[0].textContent")
    page.js("Convert.opts.masters.d = 0.1; Convert.opts.srgb.d = 0.5; Convert.render()")



def test_a_file_that_has_lost_already_has_its_own_steps(page):
    """The closest steps make it larger, and a small one may be wanted. A JXL without loss still has everything."""
    from types import SimpleNamespace as N

    from gui import compare
    kinds = ({"kind": "tiff"}, {"kind": "png"}, {"kind": "jpeg"}, {"kind": "jxl", "stored": "lossy"}, {"kind": "jxl", "stored": "lossless"}, {"kind": "jxl", "stored": ""},
             {"kind": "jxl", "treat": "jpeg", "stored": ""})
    want = [LADDER, LADDER, OF_JPEG, REDUCED, LADDER, LADDER, OF_JPEG]
    assert [page.js(f"stopsFor([{json.dumps(k)}])") for k in kinds] == want
    assert [sorted(compare.stops_for(N(**{"treat": "", "stored": "", **k}))) for k in kinds] == want                 # and the ones made ahead are these
    assert page.js("[stopsFor([]), stopsFor([{kind: 'jpeg'}, {kind: 'tiff'}])]") == [LADDER, LADDER]               # one TIFF among them: its steps
    assert page.js("[stopsFor([{kind: 'jpeg'}, {kind: 'jxl', treat: 'jpeg'}]), stopsFor([{kind: 'jpeg'}, {kind: 'jxl', stored: 'lossy'}])]") == [OF_JPEG, REDUCED]
    # A folder: of JPEGs alone, and where JXLs are ticked with them.
    page.js("window.items = App.photos.items; App.photos.items = [...items, {...items[0], id: 'j1', kind: 'jxl', stored: 'lossy', treat: ''}]; Compare.scope = 'folder'")
    try:
        assert page.js("[['jpeg'], ['jpeg', 'jxl']].map(k => { App.kinds = new Set(k); return Compare.stops; })") == [OF_JPEG, REDUCED]
        # Convert's list for the copies of JPEGs is what it was.
        assert page.js("(() => { App.kinds = new Set(['jpeg']); return offered(); })()") == [0, 0.3, 0.5, 0.7, 1, 2]
    finally:
        page.js("App.photos.items = items; App.kinds = new Set(['jpeg']); Compare.scope = 'photo'")
    opened(page, "jpeg", 5500, {0: 4500, 0.5: 4000, 10: 200, 15: 100})
    assert list(rows(page)) == OF_JPEG
    page.js("Compare.d = 5; Compare.paint(); Compare.stepStop(1)")
    assert page.js("Compare.d") == 10
    opened(page, "tiff", 100000, {0: 60000})
    page.js("Compare.paint()")
    assert list(rows(page)) == LADDER                                                                               # the list on the page follows


def test_from_a_tiff_to_a_jpeg_and_back(page):
    page.js("window.suits = d => { Compare.wished = null; const a = Compare.suit(d, REDUCED), b = Compare.suit(a, STOPS); return [a, b, Compare.wished]; }")
    assert [page.js(f"suits({d})") for d in (0.1, 0.05, 0.3, 1, 0, 0.13)] == \
        [[0.3, 0.1, None], [0.3, 0.05, None], [0.3, 0.3, None], [1, 1, None], [0, 0, None], [0.13, 0.13, None]]       # a typed one stays
    # To a JXL that holds a JPEG: the closest of its steps for one of the others' steps, never for a number that was typed.
    page.js("window.packs = d => { Compare.wished = null; const a = Compare.suit(d, OF_JPEG), b = Compare.suit(a, STOPS); return [a, b, Compare.wished]; }")
    assert [page.js(f"packs({d})") for d in (0.05, 0.1, 0.3, 0.5, 0.7, 1, 0, 0.13)] == \
        [[0.5, 0.05, None], [0.5, 0.1, None], [0.5, 0.3, None], [0.5, 0.5, None], [0.5, 0.7, None], [1, 1, None], [0, 0, None], [0.13, 0.13, None]]
    page.js("window.had = [App.state.settings.d, Compare.d, Compare.wished]")
    try:
        opened(page, "jpeg", 5500, {0: 4500})
        page.js("Compare.d = Compare.suit(0.1, REDUCED); App.state.settings.d = 0.1; Compare.remember()")
        assert page.js("[Compare.d, Compare.saveTimer && App.state.settings.d]")[0] == 0.3
        time.sleep(1.1)
        assert page.js("App.state.settings.d") == 0.1                                                                # the next start with a TIFF is not at 0.3
        page.js("Compare.choose(1)")
        assert page.js("[Compare.jpegs, Compare.wished, Compare.suit(1, STOPS)]") == [1, 0.1, 0.1]                    # chosen for a JPEG: the TIFFs keep their own
    finally:
        page.js("clearTimeout(Compare.saveTimer); Compare.jpegs = null; [App.state.settings.d, Compare.d, Compare.wished] = had")


def test_a_jpeg_opens_where_it_loses_nothing(tmp_path):
    """0 is what is recommended for it, whatever a TIFF was looked at before; a distance somebody chose for
    a JPEG stays theirs until the program ends, and the TIFFs keep their own."""
    import tifffile
    from PIL import Image
    d, r = tmp_path / "in", np.random.default_rng(4)
    d.mkdir()
    for n in "ab":
        Image.fromarray(r.integers(90, 160, (240, 320, 3), np.uint8)).save(d / f"{n}.jpg", quality=80)
    for n in "cd":
        tifffile.imwrite(d / f"{n}.tif", r.integers(9000, 16000, (240, 320, 3), np.uint16), photometric="rgb", software="Capture One")
    with drive.Session([d], data=tmp_path / "data") as s:
        s.js("language('en'); App.state.settings.hinted = true")
        s.wait("App.photos?.done", 60)

        def at(name, more=""):
            s.js(f"Compare.open(App.photos.items.find(i => i.name === '{name}').id{more})")
            s.wait("Compare.photo && !Compare.opening", 60)
            return s.js("[Compare.d, Compare.item.name]") == [s.js("+$('#ladder .on')?.dataset.d"), name] and s.js("Compare.d")
        assert at("c.tif") == 0.1
        assert at("a.jpg") == 0 and s.js("$('#ladder .on .n').textContent") == "Lossless, recommended"
        assert [at("b.jpg"), at("d.tif"), at("a.jpg")] == [0, 0.1, 0]
        assert s.js("Compare.wished") == 0.1                                       # the next start with a TIFF is there
        # The folder, of all kinds and back: a TIFF's distance is not the JPEG's either.
        s.js("Compare.setScope('folder')")
        assert s.js("Compare.d") == 0.1
        s.js("Compare.setScope('photo')")
        assert s.js("[Compare.d, Compare.item.name]") == [0, "a.jpg"]
        # A place of the folder is looked at as it was shown there, and that is no choice for the next one.
        s.js("Compare.setScope('folder'); Compare.choose(0.5)")
        s.js("Compare.scope = 'photo'; Sheet.hide()")
        assert at("b.jpg", ", { x: 100, y: 100 }") == 0.5
        assert at("a.jpg") == 0
        # Chosen by hand for a JPEG: the next one opens there, too, also after a TIFF at another one.
        s.js("Compare.choose(1)")
        assert at("b.jpg") == 1
        assert at("c.tif") == 0.5                                                    # (as chosen in the folder of all kinds) what was chosen for a JPEG is no wish for a TIFF
        s.js("Compare.choose(0.05)")
        assert [at("a.jpg"), at("d.tif")] == [1, 0.05]
        # 0.3 and 0.7 are typed for a JPEG, and stay what was typed; a step of a TIFF is none of a JPEG's.
        for d_ in (0.3, 0.7, 0.13):
            at("a.jpg")
            s.js(f"$('#d-num').value = '{d_}'; $('#d-num').dispatchEvent(new Event('change'))")
            assert s.js("[Compare.d, $$('#ladder .on').length, $('#d-num').value]") == [d_, 0, str(d_)]
            at("b.jpg")
            assert s.js("[Compare.d, $$('#ladder .on').length, $('#d-num').value]") == [d_, 0, str(d_)]
        at("a.jpg")
        s.js("Compare.choose(0); Compare.setScope('folder'); Compare.choose(0.3)")      # a place of the folder at 0.3
        s.js("Compare.scope = 'photo'; Sheet.hide()")
        assert at("b.jpg", ", { x: 100, y: 100 }") == 0.5
        assert [at("a.jpg"), at("c.tif")] == [0, 0.3]
        # A TIFF's step asked for in Convert is no number that was typed for a JPEG; 0.3 from its list of copies is shown as it is.
        at("c.tif")
        s.js("Compare.lookAt(0.1, 'photo')")
        assert s.js("[Compare.d, Compare.typed, Compare.suit(0.1, OF_JPEG), Compare.suit(0.5, STOPS)]") == [0.1, None, 0.5, 0.1]
        at("a.jpg")
        s.js("Compare.lookAt(0.3, 'photo')")
        assert s.js("[Compare.d, $('#d-num').value]") == [0.3, "0.3"]
        # Asked for in Convert.
        at("a.jpg")
        s.js("Compare.choose(0); Compare.lookAt(1, 'photo')")
        assert [s.js("Compare.d"), at("b.jpg"), at("d.tif")] == [1, 1, 0.1]
        assert not [x for x in s.log if "409" not in x], s.log


def test_a_distance_between_two_steps_stays_what_it_is(page):
    """0.2 and 3 were steps once: a setting kept from then is a typed value now."""
    for d in (0.2, 3):
        opened(page, "tiff", 100000, {0: 60000, d: 9000})
        page.js(f"Compare.d = {d}; Compare.paint()")
        assert page.js("[Compare.d, $$('#ladder .on').length, $('#d-num').value, $('#use').disabled, $('#use').textContent]") == \
            [d, 0, str(d), False, f"Convert with {d}"]
        page.js("Compare.stepStop(1)")
        assert page.js("Compare.d") == {0.2: 0.3, 3: 5}[d]                            # one press goes to the next step
        page.js(f"App.kinds = new Set(['jpeg']); Convert.task = 'srgb'; Convert.touched = true; Convert.typing = false; Object.assign(Convert.opts.srgb, {{format: 'jxl', d: {d}}}); go('convert'); Convert.render()")
        assert page.js("[Convert.opts.srgb.d, $('#cv select').value, $('#cv .distance').value]") == [d, "other", str(d)]
        page.wait(f"Convert.plan?.task === 'srgb' && Convert.plan.opts.d === {d}")     # and the server takes it as it is
        assert page.js("Convert.plan.todo") == 2
    page.js("Convert.opts.srgb.d = 0.5; Convert.render()")


@pytest.mark.parametrize("width,height", [(1440, 1100), (1280, 690), (1000, 640)])
@pytest.mark.parametrize("kind", ["tiff", "jpeg"])
def test_no_word_of_the_ladder_is_cut(page, width, height, kind):
    opened(page, kind, 100000, {0: 60000, 0.05: 16000, 0.5: 5000, 1: 123456, 5: 20})
    page.resize(width, height)
    try:
        for lang in ("en", "pt"):
            page.js(f"language('{lang}')")
            for d in LADDER if kind == "tiff" else OF_JPEG:
                page.js(f"Compare.d = {d}; Compare.paint()")
                cut = page.js("[[$('#cmp-kind'), $('#ladder p')], ...$$('#ladder button').map(b => [$('.n', b), $('.s', b)]), [$('#step-says')]].flatMap(l => l.filter(e => e).filter(e => e.offsetParent && (e.scrollWidth > e.clientWidth + 1 || "
                              "e.getBoundingClientRect().right > $('#cmp-panel').getBoundingClientRect().right)).map(e => e.textContent))")
                assert cut == [], (lang, d)
    finally:
        page.js("language('en')")
        page.resize(1440, 1100)


@pytest.mark.parametrize("width,height", [(1440, 1100), (1000, 640)])
@pytest.mark.parametrize("kind", ["tiff", "jpeg"])
def test_no_line_of_the_ladder_moves_when_one_is_chosen(page, width, height, kind):
    """Its explanation opened inside the list: a second quick click hit the neighbour."""
    opened(page, kind, 100000, {0: 60000, 0.05: 16000, 0.5: 5000, 1: 123456, 5: 20})
    page.resize(width, height)
    try:
        for lang in ("en", "pt"):
            page.js(f"language('{lang}')")
            seen = {}
            for d in LADDER if kind == "tiff" else OF_JPEG:
                page.js(f"Compare.d = {d}; Compare.paint()")
                seen[d] = page.js("$$('#ladder button').map(b => b.offsetTop + '/' + b.offsetHeight)")
                assert page.js("$('#step-says').textContent") == page.js("dist(Compare.d) + ' ' + $('#ladder .on .m').textContent")
                assert page.js("$$('#ladder .m').every(e => !e.offsetParent)")
            assert len({tuple(x) for x in seen.values()}) == 1, (lang, seen)
    finally:
        page.js("language('en')")
        page.resize(1440, 1100)


def test_the_words_of_a_step_give_way_to_the_verdict(page):
    opened(page, "tiff", 100000, {0: 60000, 0.5: 5000, 0.7: 4000, 1: 3000, 2: 2000})
    line = lambda d, score: page.js(f"(() => {{ Compare.results.get(Compare.key({d})).score = {score}; Compare.d = {d}; Compare.paint(); return $('#ladder .on .m').textContent; }})()")
    for d, score, own in ((0.5, "null", True), (0.5, 88, True), (0.5, 79.9, False), (1, 80, True), (1, 79, False), (0.7, 40, True), (2, 60, True)):
        said = line(d, score)
        assert (said == page.js(f"t('d.{d}.m')")) == own and (said == page.js("t('d.harder')")) != own, (d, score, said)
    opened(page, "copy", 3000, {0: 9000, 1: 900, 2: 500})
    page.js("Compare.scope = 'copy'")
    try:
        assert page.js("Compare.stepSays(2, '')[1]") == "Smaller still, for sending" != page.js("t('d.2.m')")
    finally:
        page.js("Compare.scope = 'photo'")


@pytest.mark.parametrize("kind,task", [("tiff", "masters"), ("jpeg", "srgb"), ("jxl", "srgb")])
def test_a_high_distance_goes_from_compare_to_a_file(tmp_path, kind, task):
    """5, chosen in Compare, taken to Convert by the button and really converted: the same size as was shown."""
    import tifffile
    from PIL import Image

    from gui import engine
    d = tmp_path / "in"
    d.mkdir()
    y, x = np.mgrid[0:600, 0:800]
    a = np.stack([20000 + 12000 * np.sin(x / 40 + c) * np.cos(y / 30) for c in range(3)], -1) + np.random.default_rng(3).normal(0, 900, (600, 800, 3))
    a = np.clip(a, 0, 65535).astype(np.uint16)
    tif = (d if kind == "tiff" else tmp_path) / "a.tif"
    tifffile.imwrite(tif, a, photometric="rgb", software="Capture One")
    if kind == "jpeg":
        Image.fromarray((a >> 8).astype(np.uint8)).save(d / "a.jpg", quality=95)
    if kind == "jxl":
        s = engine.Serve(engine.ENCODER, engine.encoder_opts(0, 4))
        s.job(tif, d)
        s.close()
    before = {f.name: f.read_bytes() for f in d.iterdir()}
    with drive.Session([d], data=tmp_path / "data", size=(1440, 1100)) as s:
        s.js("language('en'); App.state.settings.hinted = true")
        s.wait("App.photos?.done", 60)
        s.js("Compare.open(App.photos.items.find(i => i.name === 'a.%s').id)" % {"tiff": "tif", "jpeg": "jpg", "jxl": "jxl"}[kind])
        s.wait("Compare.photo && !Compare.opening", 60)
        s.js("Compare.choose(5)")
        s.wait("Compare.r?.d === 5 && Compare.r.size && !$('#use').disabled", 120)
        size = s.js("Compare.r.size")
        assert s.js("[$('#use').textContent, $('#use-note').hidden]") == ["Convert with 5" if kind == "tiff" else "sRGB copies with 5", False]
        s.js("$('#use').click()")
        s.wait(f"App.screen === 'convert' && Convert.plan?.task === '{task}' && Convert.plan.opts.d === 5 && !$('#cv-go').disabled", 60)
        assert s.js("[$('#cv select').value, $('#cv .distance').value]") == ["other", "5"] and "Above 2, artifacts become visible." in s.js("$('#cv').innerText")
        s.js("$('#cv-go').click()")
        s.wait("Convert.run?.state === 'done'", 120)
        assert s.js("[Convert.run.ok, Convert.run.failed_n, Convert.run.kept_n]") == [1, 0, 0]
        made = Path(s.js("Convert.run.folder")) / "a.jxl"
        assert abs(made.stat().st_size - size) < 400
    assert {f.name: f.read_bytes() for f in d.iterdir()} == before                    # the original is where it was


# --- what Sync is doing, in the middle of its page (now.js) --------------------------------------------------

def at_work(bar=None, i=2, dry=False, word="", stopping=False, phase="running", step=None, said=("good", "nothing"), at=1_800_000_000):
    """What the server says of a run at its step i; word: it has ended so."""
    steps = [{"name": n, "first": f, "last": 480 if dry else None, "state": "good" if k < len(said) else "waiting", "result": {"state": "stopped" if said[k] == "stopped" else "ok", "say": said[k], "total": None if said[k] == "nothing" else FULL, "spent": 60,
              "said": [], "left_out": []} if k < len(said) else None} for k, (n, f) in enumerate(STEPS)]
    bar = None if bar is None else {"kind": "photos", "a": 1240, "n": 3500, "sure": True, "x": 0.35, "made": 1240, "check": False, "row": 2, "rows": 3, "rate": 42.3, "left": 4800,
                   "scope": "step", "steady": True, "name": STEPS[i][0], **bar}
    now = {"name": STEPS[i][0], "state": "running", "dry": dry, "row": 2, "rows": 3, "folder": "E:\\2025", "found": 9, "step": step, "photo": None, "errors": 0, "need": 0, "spent": 9}
    r = {"bar": bar, "dry": dry, "whole": True, "done": bool(word), "i": i, "phase": phase, "stopping": stopping, "killed": False, "at": at, "spent": 600, "word": word,
         "now": now if bar and not word else None, "over": None, "covers": ["2024"], "gaps": [], "others": [], "steps": steps}
    presets = [{"name": n, "why": [], "asks": "", "rows": [{"src": "E:\\2024", "dst": "", "mode": 7, "marker": "", "from": "A", "to": "B"}], "after": [], "of": n, "counted": at, "changes": [],
                "again": False, "uncounted": False, "pace": None, "first": f, "list": None, "said": "", "origin": "tiff", "dest": "jxl", "how": "", "distance": 0.7, "tag": False,
                "guard": False} for n, f in STEPS]
    results = {s["name"]: {**s["result"], "at": at, "ran": not dry, "rows": [], "stale": False, "changed": False, "items": []} for s in steps if s["result"]}
    return {"folder": "E:\\kit", "version": "9", "problem": "", "reading": False, "error": "", "busy": not word, "presets": presets, "results": results, "look": r["now"],
            "waiting": [] if word or stopping else [n for n, _ in STEPS[i + 1:]], "steps": [n for n, _ in STEPS], "steps_problem": None, "gaps": [], "programs": [], "routine": r, "other": None, "cut": None}


@pytest.fixture(scope="module")
def middle(page):
    """Shows one of these states; what stands there, and where."""
    page.js("window.wasToday = Today.s; go('today')")

    def show(lang="en", **k):
        page.js("App.lang = '%s'; Go.seen = 0; Today.set(%s)" % (lang, json.dumps(at_work(**k))))
        return page.js("""(() => { const q = s => $('#td-now ' + s), w = s => q(s).textContent, bar = q('.track'), top = s => Math.round(q(s).getBoundingClientRect().top * 4) / 4;
            return {shown: !$('#td-now').hidden, name: w('.step b'), place: w('.step span'), look: w('.step em'), big: w('h1 u'), of: w('h1 span'), time: w('.time'), more: w('.more'), cls: $('#td-now').className,
                    x: parseFloat(q('.track i').style.width), now: bar.getAttribute('aria-valuenow'), says: bar.getAttribute('aria-valuetext'), label: bar.getAttribute('aria-label'), title: document.title,
                    tops: ['.step', 'h1', '.track', '.time', '.more', '.parts'].map(top), left: q('h1 span').getBoundingClientRect().left, high: $('#td-now').offsetHeight,
                    parts: $$('.parts li').map(e => [e.className, e.getAttribute('aria-label')]), head: !!$('#td header'), panel: $('#td-panel').textContent,
                    cut: ['.time', '.more', 'h1 span', '.step span'].filter(s => q(s).scrollWidth > q(s).clientWidth + 1), cards: $$('.preset').map(e => e.textContent), on: $$('.preset.on').map(e => e.dataset.preset)}; })()""")
    yield show
    page.resize(1440, 1100)
    page.js("App.lang = 'en'; Today.set(wasToday); go('photos')")


def test_the_middle_says_how_far_it_is(middle):
    m = middle(bar={})
    assert (m["name"], m["place"], m["big"], m["of"]) == ("SRGB", "step 3 of 5, folder 2 of 3", "1,240", "of 3,500 photos") and m["shown"] and not m["look"] and not m["head"]
    assert m["time"] == "About 1 h 20 min left in this step" and re.fullmatch(r"42 photos a minute  ·  this step ends around \d+:\d[05] [AP]M", m["more"])
    assert (m["x"], m["now"], m["label"]) == (35, "35", "SRGB, step 3 of 5, folder 2 of 3") and m["says"] == "1,240 of 3,500 photos. About 1 h 20 min left in this step"
    assert m["title"] == "35% - 1240/3500 - SRGB (3/5) - JXL Photo " + paths.version()
    assert m["parts"] == [["good", "MASTERS: done"], ["good", "JPEG: done"], ["at", "SRGB: at work"], ["wait", "MOBILE: waiting"], ["wait", "JPEG_MOBILE: waiting"]]
    assert "3,500" not in m["panel"] and "1 h 20" not in m["panel"]                  # not said twice
    assert m["on"] == ["SRGB"] and "At work" in m["cards"][2] and "Waiting" in m["cards"][3] and "3 made" in m["cards"][0]
    assert middle(bar={"sure": False, "scope": "folder"})["of"] == "of at least 3,500 photos"
    assert middle(bar={"kind": "here"})["of"] == "of 3,500 photos in this folder" and middle(bar={"kind": "here", "rows": 1, "row": 1})["of"] == "of 3,500 photos"
    m = middle(bar={"kind": "passed", "made": 12, "left": None})
    assert m["of"] == "of 3,500 photos gone through in this folder" and m["time"] == "12 made so far" and m["more"] == ""
    m = middle(i=4, bar={"left": 30}, said=["good"] * 4)
    assert m["time"] == "Less than a minute left" and m["more"] == "42 photos a minute"
    assert middle(i=4, bar={}, said=["look"] + ["good"] * 3)["parts"][0] == ["bad", "MASTERS: 3 made, 1 of them replaced an older JXL. 9 stay as they are."]


def test_the_middle_in_a_check_a_stop_and_a_look(middle):
    m = middle("pt", bar={"check": True, "a": 0, "x": 0, "left": None, "rate": None}, step=[800, 3837])
    assert m["time"] == "Conferindo 2025: 800 de 3.837" and m["more"] == "As fotos vêm depois da conferência" and m["cls"] == "is-check"
    m = middle("pt", bar=None, phase="checking")
    assert m["big"] == "Preparando" and m["time"] == "Conferindo se tudo está como você viu" and m["x"] == 0
    assert middle("pt", bar=None, phase="first", i=1, said=("good",))["time"] == "O jpeg_sem_tiff.py está procurando fotos"
    m = middle("pt", bar={"x": 1}, said=("good", "nothing", "good"))                 # the instant after a step
    assert m["time"] == "Pronto" and m["cls"] == "" and m["x"] == 100
    m = middle("pt", bar={}, stopping=True)
    assert m["cls"] == "is-stop" and m["time"].startswith("As fotos já começadas") and not m["more"] and m["big"] == "1.240"
    m = middle("pt", dry=True, bar={"kind": "folders", "a": 2, "n": 3, "check": True, "left": None}, step=[800, 3837])
    assert m["look"] == "Só olhando: nenhuma foto é gravada" and (m["big"], m["of"], m["place"]) == ("Pasta 2", "de 3", "etapa 3 de 5")
    assert m["more"] == "Da última vez, esta etapa levou 8 minutos"


def test_the_middle_at_the_end(middle):
    five = ["good", "nothing", "good", "good", "good"]
    m = middle("pt", word="good", i=4, said=five, bar={"x": 1})
    assert (m["name"], m["big"], m["x"], m["cls"], m["title"]) == ("5 de 5 etapas feitas", "Pronto", 100, "is-good", "JXL Photo " + paths.version())
    m = middle("pt", word="look", i=4, said=["look"] + five[1:], bar={"x": 1})
    assert (m["big"], m["cls"]) == ("Terminou", "is-see") and m["time"].startswith("Algo precisa")
    m = middle("pt", word="stopped", bar={}, said=["good", "good", "stopped"])
    assert (m["name"], m["big"], m["x"]) == ("2 de 5 etapas feitas", "Parado", 35)
    assert "Parado: 3 feitos" in m["cards"][2] and "Não começou" in m["cards"][3] and "Em dia" in m["cards"][0]
    m = middle("pt", word="over", i=0, bar=None, said=[])
    assert (m["big"], m["x"], m["time"]) == ("Não começou", 0, "Os detalhes estão ao lado")
    assert not middle("pt", word="good", dry=True, i=4, said=five, bar={"x": 1})["shown"]


@pytest.mark.parametrize("size", [(1440, 1100), (1000, 640)])
@pytest.mark.parametrize("lang", ["en", "pt"])
def test_nothing_in_the_middle_jumps(page, middle, size, lang):
    page.resize(*size)
    states = [dict(bar={"a": a, "x": a / 3500}) for a in (0, 9, 10, 99, 100, 999, 1000, 3500)]
    lefts = {middle(lang, **k)["left"] for k in states}
    states += [dict(bar={"left": None, "rate": None}), dict(bar={"steady": False}), dict(bar=None, phase="checking"), dict(bar={}, stopping=True), dict(bar={"kind": "passed", "made": 3}), dict(bar={"sure": False}),
               dict(bar={"check": True}, step=[800, 30000]), dict(bar={"kind": "folders", "a": 2, "n": 3}, dry=True), dict(word="good", said=["good"] * 5, bar={"x": 1}, i=4)]
    got = [middle(lang, **k) for k in states]
    assert len(lefts) == 1 and len({tuple(m["tops"]) for m in got}) == 1 and len({m["high"] for m in got}) == 1, [m["tops"] for m in got]
    assert not [m["cut"] for m in got if m["cut"]] and got[0]["high"] < size[1] * 0.4


def test_the_time_that_is_left_runs_on_and_is_not_said_after_a_sleep(page, middle):
    middle(bar={"left": 130})
    say = "Today.at = Date.now() - %d; Now.render(); $('#td-now .time').textContent"
    assert page.js(say % 0) == "About 2 minutes left in this step" and page.js(say % 15000) == "About 2 minutes left in this step"
    assert middle("pt", bar={"left": 70})["time"] == "Falta cerca de 1 minuto nesta etapa"
    assert page.js("App.lang = 'en'; " + say % 3600000) == "Making the photos of 2025"                    # until the server speaks again
    assert page.js("[59, 61, 1199, 4333, 11111].map(s => Now.about(s))") == ["1 minute", "1 minute", "20 minutes", "1 h 10 min", "3 h 10 min"]
