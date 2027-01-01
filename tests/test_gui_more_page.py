"""The smaller choices in the page of Convert (gui/web/more.js): what somebody new sees of them
(nothing but a third file), the words for each choice, and the warning of film scans.

  nobody opened "More options"      no row of it is seen; PNG stands beside JPEG and JPEG XL
  scans at 0                        no warning; above 0, by whoever: the one sentence, in the row and in the panel
  other photos are opened           the distance chosen for scans ends: what the settings say holds again
  a choice made by the keyboard     it stays on the same control, whatever rows came or went
  no scans here                     no row for them; still being looked for: the row
  the settings give scans a distance     shown as chosen, with the sentence; so does "the same as the others"
  a routine                         its page says what the settings say, never what was chosen here
  the original beside               off; dimmed with its reason where it is not done, also when the way changes
  other colours                     a third part of the switch, once chosen; no way to Compare from there, and it is said
  the command                       only when asked; gone as soon as a choice is another one
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import paths, shell  # noqa: E402
from gui.dev import drive  # noqa: E402
from test_gui_light import noisy  # noqa: E402
from test_gui_more import WIDE, layered, profile  # noqa: E402

pytestmark = pytest.mark.skipif(not shell.EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs Edge and the tools")
LANGS = pytest.mark.parametrize("lang", ["en", "pt"])
READY = "Convert.plan && !Convert.waiting && !Convert.plan.reading && Convert.plan.task === Convert.task && App.photos.done"
WARN = {"en": "A scan can only be redone from the film.", "pt": "Um scan só pode ser refeito a partir do filme"}


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    from PIL import Image
    d = tmp_path_factory.mktemp("page")
    (d / "Trip" / "in").mkdir(parents=True), (d / "Plain").mkdir()
    for f, soft in ((d / "Trip/in/a.tif", "Capture One"), (d / "Trip/scan.tif", "SilverFast 8"), (d / "Plain/a.tif", "Capture One")):
        tifffile.imwrite(f, noisy(), photometric="rgb", software=soft, iccprofile=WIDE)
    Image.fromarray((noisy(4) >> 8).astype("uint8")).save(d / "Trip/j.jpg", quality=95)
    layered(d / "Trip/layers.tif")
    (d / "Papier.icc").write_bytes(profile())
    (d / "data").mkdir()
    (d / "data" / "settings.json").write_text(json.dumps({"recent": [str(d / "Plain"), str(d / "Trip")]}), "utf-8")
    with drive.Session([d / "Trip"], data=d / "data", size=(1200, 860), env={"JXLPHOTO_SETTINGS": ""}) as s:
        s.dir = d
        s.wait("App.photos?.done && App.about")
        s.js("App.state.settings.hinted = true; window.realPost = post; go('convert')")
        s.wait(READY)
        yield s
        assert not [x for x in s.log if "409" not in x and "status of 400" not in x], s.log


def fresh(s, task="masters", lang="en", more=True):
    s.js(f"language('{lang}'); for (const k of TASKS) Convert.opts[k] = {{ ...App.state.defaults[k] }}; Ways.reset(); More.cmd = null; Convert.task = '{task}'; Convert.touched = true; Convert.showSetup = true; Convert.run = null; Convert.plan = null; go('photos'); go('convert')")
    s.wait(READY)
    s.js(f"$('#cv details').open = {json.dumps(more)}")


def choose(s, js):
    s.js(js)
    s.js("new Promise(r => setTimeout(r, 60))")
    s.wait(READY)


def text(s, css):
    return s.js(f"$({json.dumps(css)})?.innerText ?? ''").replace("\u00a0", " ")


def labels(s, css="#cv details .label"):
    return s.js(f"$$({json.dumps(css)}).map(x => x.innerText)")


@LANGS
def test_what_somebody_new_sees(page, lang):
    s = page
    fresh(s, "masters", lang, more=False)
    assert s.js("$('#cv details').open") is False and s.js("$('#mo-scan').checkVisibility()") is False and s.js("$('#cmd-show').checkVisibility()") is False
    said = text(s, "#cv-panel")
    assert WARN[lang] not in said and ("copied beside" if lang == "en" else "copiado para o lado") not in said
    fresh(s, "srgb", lang, more=False)
    assert s.js("$$('[data-format]').map(b => [b.dataset.format, b.ariaChecked])") == [["jpeg", "true"], ["jxl", "false"], ["png", "false"]]
    fresh(s, "phone", lang, more=False)
    assert s.js("$$('[data-format]').map(b => b.dataset.format)") == ["jxl", "jpeg", "png"] and "Adobe" not in s.js("$('#cv').innerText")
    assert ("This is the recipe for the phone." if lang == "en" else "Esta é a receita para celular.") in text(s, "#cv")


@LANGS
def test_film_scans(page, lang):
    s, en = page, lang == "en"
    fresh(s, "masters", lang)
    assert s.js("$('#mo-scan').value") == "0" and s.js("$('#mo-scan-warn')") is None
    assert ("1 film scan (TIFF) is kept lossless." if en else "1 digitalização de filme (TIFF) fica sem perdas.") in text(s, "#cv-panel")
    choose(s, "{ const x = $('#mo-scan'); x.value = '0.1'; x.dispatchEvent(new Event('change')) }")
    assert WARN[lang] in text(s, "#mo-scan-warn") and WARN[lang] in text(s, "#cv-panel") and s.js("Convert.plan.opts.scan") == 0.1
    assert ("1 film scan (TIFF) is made at distance 0.1, as chosen here." if en else "1 digitalização de filme (TIFF) fica na distância 0,1, como escolhido aqui.") in text(s, "#cv-panel")
    # Photos and Compare say the same; the page of a routine what the settings say.
    s.js("go('photos')")
    assert ("made at distance 0.1, as chosen in Convert." if en else "fica na distância 0,1, como escolhido em Converter.") in text(s, "#found")
    assert ("is kept lossless" if en else "fica sem perdas") in s.js("scanSays('says.scan', { n: 1, guess: false, d: 0 })")
    s.js("go('convert')")
    s.wait(READY)
    choose(s, "{ const y = $('#mo-scan'); y.value = '0'; y.dispatchEvent(new Event('change')) }")
    assert s.js("[Convert.opts.masters.scan, !!$('#mo-scan-warn')]") == [None, False]                          # as the settings say: nothing of one's own
    # The user's own settings give them a distance: shown as chosen, and warned of all the same.
    s.js("App.about.scan_distance = 0.3; Convert.render()")
    s.wait(READY)
    assert s.js("$('#mo-scan').value") == "0.3" and WARN[lang] in text(s, "#mo-scan-warn")
    s.js("App.about.scan_distance = null; Convert.render()")
    s.wait(READY)
    assert s.js("$('#mo-scan').value") == "same" and WARN[lang] in text(s, "#mo-scan-warn") and WARN[lang] in text(s, "#cv-panel")
    choose(s, "Convert.set('d', 0)")
    assert s.js("$('#mo-scan-warn')") is None and WARN[lang] not in text(s, "#cv-panel")
    s.js("App.about.scan_distance = 0")


def recent(s, name):
    n = s.js("get('state')")["settings"]["recent"]
    s.js(f"post('recent', {{ n: {next(x['n'] for x in n if x['name'] == name)} }}).then(r => Photos.set(r))")
    s.wait(f"App.photos.root.endsWith('{name}') && App.photos.done")


def test_the_distance_of_scans_ends_with_the_folder(page):
    s = page
    fresh(s)
    choose(s, "Convert.set('d', 0); Convert.set('scan', 0.5)")
    assert "made at distance 0.5" in text(s, "#cv-panel") and WARN["en"] in text(s, "#cv-panel")
    recent(s, "Plain")
    assert s.js("[Convert.opts.masters.scan, Convert.opts.masters.d]") == [None, 0]
    # Still being looked for: a distance that is chosen is said; and so is that nobody knows the settings yet.
    s.js("Convert.set('scan', 0.5)")
    recent(s, "Trip")
    s.js("go('convert')")
    s.wait(READY)
    assert s.js("Convert.plan.opts.scan") is None and WARN["en"] not in text(s, "#cv-panel") and s.js("$('#mo-scan').value") == "0"
    s.js("Convert.opts.masters.scan = 0.5; window.p = { ...Convert.plan, scans: { n: 0, guess: false, d: null, chosen: true }, looking: true, opts: { ...Convert.plan.opts, scan: 0.5 } }; Convert.plan = window.p; Convert.paint()")
    said = text(s, "#cv-panel")
    assert "still being found out: those are made at distance 0.5, as chosen here." in said and WARN["en"] in said
    s.js("window.said_ = App.about; App.about = null; Convert.plan = { ...window.p, opts: { ...window.p.opts, scan: null } }; Convert.paint()")
    assert "still being found out." in text(s, "#cv-panel")
    s.js("Convert.opts.masters.scan = null; emit('about', window.said_)")
    s.wait(READY)
    assert s.js("App.about.scan_distance") == 0 and "found out" not in text(s, "#cv-panel")


WHO = "(e => (e.id || '') + '|' + (e.closest('.line')?.querySelector('.label')?.innerText || '') + '|' + (e.nodeName === 'SELECT' ? e.value : e.innerText))(document.activeElement)"


def test_the_keyboard_stays_where_it_was(page):
    s = page
    fresh(s)
    in_row = lambda label, n, css="button": f"$$('{css}', $$('#cv .line').find(r => $('.label', r)?.innerText === '{label}'))[{n}]"
    put = lambda v: f"x.value = '{v}'; x.dispatchEvent(new Event('change', {{ bubbles: true }}))"
    for task, x, do, now in [
            ("masters", in_row("Distance", 0, "select"), put(0.3), "|Distance|0.3"),
            ("masters", in_row("Check every file", 1), "x.click()", "|Check every file|No"), ("masters", in_row("Check every file", 0), "x.click()", "|Check every file|Yes"),
            ("masters", "$('#mo-scan')", put(0.1), "mo-scan|Film scans|0.1"), ("masters", "$('#mo-scan')", put(0), "mo-scan|Film scans|0"),
            ("masters", in_row("Originals of incomplete JXLs", 1), "x.click()", "|Originals of incomplete JXLs|Copy them too"),
            ("phone", "$('#cv [data-format=png]')", "x.click()", None), ("phone", in_row("Bits per colour", 1), "x.click()", "|Bits per colour|16 bits"),
            ("phone", in_row("Other colours", 0), "x.click()", "|Other colours|Adobe RGB")]:
        if s.js("Convert.task") != task:
            fresh(s, task)
        assert s.js(f"!!({x})"), x
        before = s.js(f"{{ const x = {x}; x.focus(); {do}; {WHO} }}")
        s.js("new Promise(r => setTimeout(r, 60))")
        s.wait(READY)
        after = s.js(WHO)
        assert before == after and (after == now if now else after.startswith("|File|PNG")), (x, before, after)


def test_no_row_for_scans_where_there_are_none(page):
    s = page
    fresh(s)
    try:
        s.js("App.photos.items.find(i => i.treat === 'scan').treat = 'was'; Convert.render()")
        s.wait(READY)
        assert "Film scans" not in labels(s) and "Originals of incomplete JXLs" in labels(s)
        s.js("App.photos.done = false; Convert.render()")
        assert "Film scans" in labels(s)
    finally:
        s.js("App.photos.done = true; App.photos.items.find(i => i.treat === 'was').treat = 'scan'")


def test_the_estimate_knows_the_distance_of_scans(page):
    s = page
    fresh(s)
    size = lambda: s.js("Compare.estimates[Compare.ek(Convert.plan.opts.d, false, Convert.plan.opts.e)]?.r?.size")
    s.wait("Compare.estimates[Compare.ek(Convert.plan.opts.d, false, Convert.plan.opts.e)]?.r")
    whole = size()
    choose(s, "Convert.set('scan', 1)")
    s.wait("Compare.estimates[Compare.ek(Convert.plan.opts.d, false, Convert.plan.opts.e)]?.r")
    assert size() < whole * 0.8


@LANGS
def test_the_original_beside(page, lang):
    s, en = page, lang == "en"
    fresh(s, "masters", lang)
    on = lambda: s.js("$$('#mo-beside .seg button').map(b => [b.ariaPressed, b.disabled])")
    assert on() == [["true", False], ["false", False]]
    choose(s, "$$('#mo-beside .seg button')[1].click()")
    assert on() == [["false", False], ["true", False]] and ("the original is copied beside it" if en else "o original é copiado para o lado dele") in text(s, "#cv-panel")
    for n, why in ((8, "Not needed here" if en else "Aqui não precisa"), (3, "would take the copy for another photo" if en else "tomaria a cópia por outra foto")):
        choose(s, f"Ways.pick({n})")
        assert on() == [["true", True], ["false", True]] and why in text(s, "#mo-beside") and s.js("Convert.plan.opts.beside") is False
        assert ("copied beside" if en else "copiado para o lado") not in text(s, "#cv-panel")
    choose(s, "Ways.pick(null)")
    assert on() == [["false", False], ["true", False]] and s.js("Convert.plan.opts.beside") is True
    # What is there already is not looked at again, and nothing is copied for it: said, also when nothing is left to do.
    there = "it is not copied now" if en else "ele não é copiado agora"
    assert there not in text(s, "#cv-panel")
    for more, seen in (("exists_n: 2", True), ("exists_n: 2, todo: 0", True), ("prove: 1", True), ("exists_n: 2, opts: { ...Convert.plan.opts, beside: false }", False)):
        assert s.js(f"(More.besideSays({{ ...Convert.plan, {more} }}) || '').includes({json.dumps(there)})") is seen, more
    fresh(s, "srgb", lang)
    assert s.js("$('#mo-beside')") is None                                                                     # copies are never complete


@LANGS
def test_pngs_and_other_colours(page, lang):
    s, en = page, lang == "en"
    fresh(s, "phone", lang)
    choose(s, "$('[data-format=png]').click()")
    said = text(s, "#cv-panel")
    assert ("3 TIFFs and 1 JPEG become 8-bit PNGs in sRGB, up to 3,072 pixels on the long side. Lossless." if en else "3 TIFFs e 1 JPEG viram PNGs de 8 bits em sRGB, com até 3.072 pixels no lado maior. Sem perdas.") in said
    assert ("Up to " if en else "Até ") in said and s.js("$('#convert .pick')") is None and s.js("!!$('.recipe-use')")
    choose(s, "Convert.set('bits', 16)")
    assert ("become PNGs of 16 bits (or 8, where the photo holds no more) in sRGB" if en else "viram PNGs de 16 bits (ou 8, onde a foto não tem mais que isso) em sRGB") in text(s, "#cv-panel")
    assert ("16 bits, or 8 where the photo holds no more." if en else "16 bits, ou 8 onde a foto não tem mais que isso.") in text(s, "#cv")
    choose(s, "Convert.set('bits', 8)")
    choose(s, "$('#mo-colours button').click()")
    said = text(s, "#cv-panel")
    assert "in Adobe RGB" in said if en else "em Adobe RGB" in said
    assert ("to Adobe RGB" if en else "para Adobe RGB") in said and s.js("$$('#cv .seg .on').map(b => b.innerText)").count("Adobe RGB") == 2
    choose(s, "$('[data-format=jxl]').click()")
    assert ("Compare shows copies in sRGB only" if en else "O Comparar só mostra cópias em sRGB") in text(s, "#cv") and s.js("$('#convert .pick .link')") is None
    s.js("Compare.scope = 'copy'; Compare.resize()")
    assert ("Shown and measured in sRGB." if en else "Mostrada e medida em sRGB.") in s.js("$('#cmp-srgb').textContent")
    s.js("Compare.scope = 'photo'; Compare.resize()")
    choose(s, "$('#cv .recipe-use').click()")                                                                       # back to the usual one in one press
    assert s.js("[Convert.opts.phone.icc, Convert.opts.phone.format, !!$('#cv .recipe-is')]") == ["srgb", "jxl", True]
    choose(s, "$('[data-format=jpeg]').click()")
    assert ("Colours" if en else "Cores") not in labels(s, "#cv > .lines > .line .label")                       # a JPEG is sRGB unless one asks


def test_a_profile_of_ones_own(page):
    s = page
    fresh(s, "phone")
    from gui import profiles
    import hashlib
    data = (s.dir / "Papier.icc").read_bytes()
    icc = "file:" + hashlib.sha1(data).hexdigest()
    f = s.dir / "data" / "profiles" / icc[5:] / "Papier.icc"                                                    # (as the choice in the dialog leaves it: test_gui_more.py)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)
    assert profiles.is_file(icc)
    choose(s, f"More.names['{icc}'] = 'Papier'; Convert.set('icc', '{icc}')")
    assert "in Papier, up to 3,072" in text(s, "#cv-panel") and s.js("$$('#mo-colours button').map(b => b.innerText)") == ["Adobe RGB", "Papier", "Another file…"]
    choose(s, "More.names = {}; Convert.render()")                                                              # the page was loaded anew: the server knows its name
    assert "Papier" in text(s, "#mo-colours") or "Papier" in text(s, "#cv-panel")
    f.unlink()
    s.js("Convert.render()")
    s.wait("!$('#toast').hidden")
    assert "The colours are back to sRGB." in text(s, "#toast")
    s.wait(READY)
    assert s.js("Convert.opts.phone.icc") == "srgb"
    s.js("$('#toast').hidden = true")


def test_a_kept_profile_that_is_cut(page):
    s = page
    fresh(s, "phone")
    import hashlib
    data = (s.dir / "Papier.icc").read_bytes()[:-40]
    icc = "file:" + hashlib.sha1(data).hexdigest()
    f = s.dir / "data" / "profiles" / icc[5:] / "Cut.icc"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)
    s.js(f"Convert.set('icc', '{icc}')")
    s.wait("!$('#toast').hidden")
    assert "is damaged or not whole" in text(s, "#toast")
    s.wait(READY)
    assert s.js("Convert.opts.phone.icc") == "srgb"
    s.js("$('#toast').hidden = true")


@LANGS
def test_tiffs_back(page, lang):
    s, en = page, lang == "en"
    fresh(s, "masters", lang)
    s.js("Convert.task = 'tiff'; Convert.setup()")                                                              # (the row alone: no JXL lies here)
    assert s.js("Convert.task") == "masters"
    html = s.js("(() => { const o = { ...App.state.defaults.tiff }, x = el('div', {}, More.tiff(o, Convert.row)); return [$$('.on', x).map(b => b.textContent), x.textContent] })()")
    assert html[0] == ["16 bits", "ZIP", "Yes" if en else "Sim"] and ("The master's own depth" if en else "A profundidade do master") in html[1]
    html = s.js("(() => { App.about.tiff = { bits: 8, pack: 'lzw' }; const x = el('div', {}, More.tiff({ ...App.state.defaults.tiff }, Convert.row)); App.about.tiff = { bits: 16, pack: 'zip' }; return $$('.on', x).map(b => b.textContent) })()")
    assert html == ["8 bits", "LZW", "Yes" if en else "Sim"]                                                                            # what the settings say is what is shown


def test_the_command(page):
    s = page
    fresh(s)
    s.js("$('#cmd-show').click()")
    s.wait("$('#cmd-text')")
    lines = s.js("$('#cmd-text').textContent").split("\n")
    assert len(lines) == 3 and "--mode 2 --keep-folders --distance 0.1" in lines[0] and "--force-transcode" in lines[1] and lines[2].startswith("# The window also")
    s.js("Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: async x => { window.copied = x } } }); $('#cmd-copy').click()")
    s.wait("window.copied && $('#cmd-copy').textContent === 'Copied'")
    assert s.js("window.copied") == "\n".join(lines) + "\n"
    choose(s, "Convert.set('d', 0.2)")
    assert s.js("$('#cmd-text')") is None                                                                       # it would be of the choice before
    s.js("$('#cmd-show').click()")
    s.wait("$('#cmd-text')")
    assert "--distance 0.2" in text(s, "#cmd-text")
    choose(s, "Ways.pick(8)")
    assert s.js("$('#cmd-text')") is None
    s.js("$('#cmd-show').click()")
    s.wait("$('#cmd-text')")
    assert "--mode 8" in text(s, "#cmd-text")
    s.js("$('#cmd-show').click()")
    assert s.js("$('#cmd-text')") is None and s.js("$('#cmd-show').textContent") == "Show the command"


@pytest.mark.parametrize("w,h,large", [(1000, 640, 1), (860, 640, 1), (1200, 860, 1.17), (1200, 860, 2)])
def test_nothing_runs_out_of_the_page(page, w, h, large):
    s = page
    s.resize(w, h)
    s.js(f"document.documentElement.style.setProperty('--t', {large})")
    try:
        for lang in ("en", "pt"):
            for task in ("masters", "phone"):
                fresh(s, task, lang)
                if task == "phone":
                    choose(s, "$('[data-format=png]').click(); $('#mo-colours button').click()")
                s.js("$('#cmd-show').click()")
                s.wait("$('#cmd-text')")
                wide = s.js("$$('#cv .lines, #cv .lines *').filter(e => e.checkVisibility() && !e.closest('select') && e.getBoundingClientRect().right > $('#cv').getBoundingClientRect().right + 1).map(e => e.className || e.nodeName)")
                assert wide == [], (lang, task)
    finally:
        s.resize(1200, 860)
        s.js("document.documentElement.style.removeProperty('--t'); language('en')")
