"""The choices of round Y2 on the page (gui/web/convert.js, more.js, ways.js, photos.js): one's own sharpening, turned photos, the
TIFF without its small preview, another name for the export folders, "n changed" with the way back, scans that may be missed.

  the numbers     begin as the button that was on; typed with a comma or a point; the page's value is the server's, letter by letter;
                  the same in Compare; "For print" leaves none behind, and "My own" brings them back
  n changed       beside "More options", open or closed; what only repeats the settings is no change; one press takes all back
  other photos    what leaves something out, or turns it, is as usual again
  export folders  no photo in one: asked, with the folders that are there; chosen: their line is on; typed wrong: said, all as before
"""
import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from _kept_bytecode import copy_scripts  # noqa: E402
from gui import engine, paths, shell  # noqa: E402
from gui.dev import drive  # noqa: E402
from test_gui_light import noisy  # noqa: E402
from test_gui_more import WIDE  # noqa: E402
from test_gui_more_page import LANGS, READY, choose, fresh, labels, recent, text  # noqa: E402

pytestmark = pytest.mark.skipif(not shell.EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs Edge and the tools")


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    from PIL import Image
    d = tmp_path_factory.mktemp("page")
    for f, soft in ((d / "Trip/Final/TIFF16/a.tif", "Capture One"), (d / "Trip/Final/Print/b.tif", "Capture One"), (d / "Trip/RAW/scan.tif", "SilverFast 8"), (d / "Plain/_EXPORT/a.tif", "Capture One"), (d / "Film/one.tif", "SilverFast 8")):
        f.parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(f, noisy(), photometric="rgb", software=soft, iccprofile=WIDE)
    Image.fromarray((noisy(4) >> 8).astype("uint8")).save(d / "Trip/j.jpg", quality=95)
    (d / "data").mkdir()
    (d / "data" / "settings.json").write_text(json.dumps({"recent": [str(d / "Plain"), str(d / "Trip"), str(d / "Film")]}), "utf-8")
    with drive.Session([d / "Trip"], data=d / "data", size=(1200, 860), env={"JXLPHOTO_SETTINGS": "", "JXLGUI_PRESETS": "beside"}) as s:
        s.dir = d
        s.wait("App.photos?.done && App.about")
        s.js("App.state.settings.hinted = true; window.realPost = post; go('convert')")
        s.wait(READY)
        yield s
        assert not [x for x in s.log if "409" not in x and "status of 400" not in x and "/api/thumb" not in x], s.log      # (a small picture of the folder before)


put = lambda css, v: f"{{ const x = $({json.dumps(css)}); x.focus(); x.value = {json.dumps(v)}; x.dispatchEvent(new Event('change')) }}"
sharp = lambda n: f"$$('#cv .sharp .seg button')[{n}].click()"
odd = lambda s: s.js("[$('#more-n')?.innerText ?? '', !!$('#more-usual')]")


@LANGS
def test_ones_own_sharpening(page, lang):
    s, en = page, lang == "en"
    fresh(s, "phone", lang)
    assert s.js("$$('#cv .sharp .seg button').map(b => b.innerText)") == (["None", "For screens", "For print", "My own"] if en else ["Nenhuma", "Para tela", "Para impressão", "Minha"]) and s.js("$('#cv .own-sharp')") is None
    assert s.js("Convert.mine") is None or s.js("Convert.mine = null") is None
    choose(s, sharp(2)), choose(s, sharp(3))
    assert s.js("Convert.opts.phone.sharpen") == "own_3.24_77_0" == s.js("Convert.plan.opts.sharpen")            # as the one that was on
    assert s.js("$$('#cv .own-sharp input').map(x => x.value)") == [("3.24" if en else "3,24"), "77", "0"]
    choose(s, put("#cv .sharp-radius", "1,5" if not en else "1.5")), choose(s, put("#cv .sharp-amount", "130")), choose(s, put("#cv .sharp-level", "3"))
    assert s.js("Convert.plan.opts.sharpen") == "own_1.5_130_3"
    assert ("Your own sharpening: radius 1.5 px, amount 130%, threshold 3." if en else "Nitidez sua: raio 1,5 px, intensidade 130%, limiar 3.") in text(s, "#cv-panel")
    choose(s, put("#cv .sharp-radius", "abc"))
    assert s.js("Convert.plan.opts.sharpen") == "own_1.5_130_3" and s.js("$('#cv .sharp-radius').value") == ("1.5" if en else "1,5")
    choose(s, put("#cv .sharp-amount", "9999"))
    assert s.js("Convert.plan.opts.sharpen") == "own_1.5_300_3" and s.js("$('#cv .sharp-amount').value") == "300"      # what is taken is what is shown
    choose(s, sharp(2))
    assert s.js("Convert.plan.opts.sharpen") == "print" and s.js("$('#cv .own-sharp')") is None and "1.5" not in s.js("JSON.stringify(Convert.opts)")
    choose(s, sharp(3))
    assert s.js("Convert.plan.opts.sharpen") == "own_1.5_300_3"
    # Another card has its own.
    fresh(s, "srgb", lang)
    assert s.js("Convert.plan.opts.sharpen") == "none"


def test_the_pages_value_is_the_servers(page):
    rnd = random.Random(4)
    some = [[rnd.choice((rnd.uniform(0, 12), round(rnd.uniform(0.3, 10), 2), 0.005, 1.005, 2.675)), rnd.uniform(-5, 400), rnd.uniform(-2, 60)] for _ in range(300)]
    for v in page.js(f"{json.dumps(some)}.map(ownSharp)"):
        assert engine.sharpening(v) == v
    assert page.js("SHARP") == [list(x) for x in engine.SHARP]
    import jxl_recompressor as r
    assert page.js("SHARP_IS") == {k: [v["sigma"], v["gain"] * 100, v["threshold"]] for k, v in r.SHARPEN_PRESETS.items()}


def test_compare_shows_it(page):
    s = page
    fresh(s, "phone")
    s.js("Convert.mine = null; Compare.lookAt(1, 'copy')")
    s.wait("Compare.photo?.copy && !Compare.opening")
    s.js("$$('#resize .sharp .seg button')[3].click()")
    s.wait("Compare.photo?.copy?.sharpen === 'own_0.8_60_0'")
    s.js(put("#resize .sharp-amount", "200"))
    s.wait("Compare.photo?.copy?.sharpen === 'own_0.8_200_0'")
    assert s.js("Compare.photo.id.endsWith('@3072-own_0.8_200_0')") and s.js("$('#resize .bare input').disabled") is False
    s.wait("Compare.r?.full || Compare.r?.error")
    s.js("Compare.setBare(true)")
    s.wait("Compare.bare")
    s.js("Compare.setBare(false)")
    # What stands in a field is what is used, also where it was that before.
    for css, start, typed_, is_ in ((".sharp-radius", "0.3", "0.2", "0.3"), (".sharp-amount", "300", "999", "300"), (".sharp-level", "0", "0.4", "0"), (".sharp-radius", "0.3", "x", "0.3")):
        s.js(put("#resize " + css, start)), s.js(put("#resize " + css, typed_))
        n = {".sharp-radius": 0, ".sharp-amount": 1, ".sharp-level": 2}[css]
        assert s.js(f"$('#resize {css}').value") == is_ and s.js(f"String(sharpOf(Convert.opts.phone.sharpen)[{n}])") == is_, (css, typed_)
    s.js("Compare.setRecipe({ sharpen: 'own_0.8_200_0', long: 320 })")
    s.js(put("#resize .long", "100"))
    assert s.js("[$('#resize .long').value, Convert.opts.phone.long]") == ["320", 320]
    s.js("Compare.setRecipe({ long: 3072 })")
    s.wait("Compare.photo?.copy?.sharpen === 'own_0.8_200_0' && Compare.photo.copy.long_side === 3072")
    for w, lang in ((860, "pt"), (860, "en"), (1440, "pt")):
        s.resize(w, 860)
        s.js(f"language('{lang}')")
        assert s.js("$$('#resize button, #resize input').filter(x => x.getBoundingClientRect().right > $('#resize').getBoundingClientRect().right + 1).length") == 0, (w, lang)
    s.resize(1200, 860)
    s.js("language('en'); Compare.setScope('photo'); go('convert')")
    s.wait(READY)
    assert s.js("Convert.opts.phone.sharpen") == "own_0.8_200_0"


@LANGS
def test_turned_photos(page, lang):
    s, en = page, lang == "en"
    fresh(s, "srgb", lang)
    label = "Turned photos" if en else "Fotos viradas"
    row = f"$$('#cv details .line').find(r => $('.label', r).innerText === '{label}')"
    assert label in labels(s) and s.js(f"$$('button', {row}).map(b => b.ariaPressed)") == ["true", "false"]
    choose(s, f"$$('button', {row})[1].click()")
    assert s.js("Convert.plan.opts.turned") == "upright" and ("Of the photos that were JPEGs, the turned ones come out upright." if en else "Das fotos que eram JPEGs, as viradas saem em pé.") in text(s, "#cv-panel") and odd(s)[1]
    choose(s, "$('[data-format=png]').click()")
    assert label not in labels(s) and odd(s) == ["", False]                                                          # a PNG is upright always
    choose(s, "$('[data-format=jpeg]').click()")
    choose(s, "App.byHand = new Set(); App.kinds = new Set(['tiff']); App.kindsTouched = true; Photos.render(); emit('chosen')")
    assert label not in labels(s) and ("come out upright" if en else "saem em pé") not in text(s, "#cv-panel")      # no photo here was a JPEG
    choose(s, "App.kinds = new Set(['tiff', 'jpeg']); Photos.render(); emit('chosen')")
    # What the menu says is shown as chosen, and is no change.
    s.js("App.about.turned = 'upright'; Convert.opts.srgb.turned = ''; Convert.render()")
    s.wait(READY)
    assert s.js(f"$$('button', {row}).map(b => b.ariaPressed)") == ["false", "true"] and odd(s) == ["", False]
    choose(s, f"$$('button', {row})[0].click()")
    assert s.js("Convert.plan.opts.turned") == "original" and odd(s)[1] and ("the turned ones stay as the camera wrote them" if en else "as viradas ficam como a câmera gravou") in text(s, "#cv-panel")
    s.js("App.about.turned = 'original'")


@LANGS
def test_the_small_preview(page, lang):
    s, en = page, lang == "en"
    fresh(s, "masters", lang)
    label = "Small preview in the TIFF" if en else "Miniatura no TIFF"
    rows = lambda set_, now: s.js(f"(() => {{ App.about.tiff.preview = '{set_}'; const x = el('div', {{}}, More.tiff({{ ...App.state.defaults.tiff, preview: '{now}' }}, Convert.row)); App.about.tiff.preview = 'yes'; const l = $$('.line', x).find(r => $('.label', r).textContent === '{label}'); return [$$('button', l).map(b => [b.className, b.disabled]), $('small', l).textContent] }})()")
    assert rows("yes", "")[0] == [["on", False], ["", False]] and rows("yes", "no")[0] == [["", False], ["on", False]]
    now = rows("no", "")
    assert now[0] == [["", True], ["on", False]] and ("only there it is turned on again" if en else "só lá se liga de novo") in now[1]


@LANGS
def test_how_many_are_changed_and_back(page, lang):
    s, en = page, lang == "en"
    fresh(s, "masters", lang, more=False)
    assert odd(s) == ["", False] and s.js("$('#cv summary').innerText.trim()") == ("More options" if en else "Mais opções")
    choose(s, "Convert.set('e', 3)")
    assert odd(s) == [("· 1 changed" if en else "· 1 mudada"), True]
    choose(s, "Convert.set('verify', false)"), choose(s, "Convert.set('scan', 0.1)"), choose(s, "Convert.set('beside', true)")
    assert odd(s) == [("· 4 changed" if en else "· 4 mudadas"), True] and s.js("$('#cv details').open") is False
    choose(s, "Convert.set('d', 0.3)")
    assert odd(s)[0].startswith("· 4")                                                                               # (the distance stands above, for all to see)
    choose(s, "Ways.pick(8)")
    assert odd(s)[0].startswith("· 3")                                                                               # there no original is copied, whatever is chosen
    choose(s, "Ways.pick(null)")
    assert odd(s)[0].startswith("· 4")
    choose(s, "Convert.set('scan', App.about.scan_distance)")
    assert odd(s)[0].startswith("· 3")
    s.js("$('#more-usual').click()")
    s.wait(READY)
    o = s.js("Convert.plan.opts")
    assert (o["e"], o["verify"], o["scan"], o["beside"], o["d"]) == (7, True, 0, False, 0.3) and odd(s) == ["", False]
    assert s.js("$('#cv details').open") is False and s.js("document.activeElement.nodeName") == "SUMMARY"           # the press is not the one that opens it
    # The copies: sharpening of the large ones, other colours of the small ones.
    fresh(s, "srgb", lang)
    choose(s, "Convert.set('sharpen', 'screen')")
    assert odd(s)[0].startswith("· 1")
    fresh(s, "phone", lang)
    choose(s, "Convert.set('icc', 'adobe')"), choose(s, "Convert.set('sharpen', 'print')")
    assert odd(s)[0].startswith("· 1")                                                                               # (there the sharpening is no choice of the fold)
    s.js("$('#more-usual').click()")
    s.wait(READY)
    assert (s.js("Convert.plan.opts.icc"), s.js("Convert.plan.opts.sharpen")) == ("srgb", "print")


def test_by_the_keyboard_the_fold_stays_as_it_is(page):
    s = page
    fresh(s, "masters", more=True)
    choose(s, "Convert.set('e', 3)")
    s.js("$('#more-usual').focus()")
    s.key(" ")
    s.wait("Convert.opts.masters.e === 7")
    s.wait(READY)
    assert s.js("$('#cv details').open") is True and odd(s) == ["", False]


@LANGS
def test_what_the_export_folders_are_called(page, lang):
    s, en = page, lang == "en"
    fresh(s, "masters", lang)
    s.wait("Ways.info?.names?.marker")
    s.js("Ways.open = true; Convert.where()")
    line = ".way:has([data-line=export]) .mark-name"
    assert ("No photo is in a folder _EXPORT. What are your export folders called?" if en else "Nenhuma foto está numa pasta _EXPORT. Como se chamam as suas pastas de exportação?") in text(s, line)
    assert s.js("$$('#way-mark option').map(o => o.value)")[1:4] == ["Final", "Print", "RAW"] and s.js("$('#way-mark').value") == ""
    s.js(put("#way-mark", "Final"))
    s.wait("Ways.way?.mark === 'Final'")
    s.wait(READY)
    assert s.js("Convert.plan.todo") == 2 and s.js("Convert.plan.way") == {"n": 6, "sub": "", "mark": "Final"} and s.js("$('.way [data-line=export]').ariaChecked") == "true"
    assert text(s, line).split("\n")[0].startswith("Final") and ("not in a folder Final" if en else "não estão em pastas Final") in text(s, "#cv-panel")
    s.js("Ways.open = false; Convert.where()")
    assert ("Inside the export folders (Final), from all" if en else "Dentro das pastas de exportação (Final), de todas") in text(s, "#way-said")
    # Only one of the folders in there.
    s.js("Ways.open = true; Convert.where()")
    choose(s, "$('.way [data-mode=\"7\"]').click()")
    assert s.js("Convert.plan.way.mark") == "Final" and s.js("Convert.plan.todo") == 1 and s.js("$$('#way-sub option').map(o => o.value).sort()") == ["Print", "TIFF16"]
    # Another line, and back: the name is kept as long as these photos are open.
    choose(s, "Ways.pick(3)")
    assert s.js("Convert.plan.way") == {"n": 3, "sub": ""}
    choose(s, "$('.way [data-line=export]').click()")
    assert s.js("Convert.plan.way.mark") == "Final"
    # Typed: nothing a folder can be called, then one that is not here, then the usual one again.
    s.js("$('#way-name').click()")
    s.js("{ const x = $('#way-mark'); x.value = ':type'; x.dispatchEvent(new Event('change')) }")
    assert s.js("[$('#way-mark').nodeName, document.activeElement.id]") == ["INPUT", "way-mark"]
    s.js(put("#way-mark", "a/b"))
    s.wait("$('#way-wrong')")
    assert ("No folder can be called that." if en else "Nenhuma pasta pode ter esse nome.") in text(s, line + " #way-wrong") and s.js("Ways.way.mark") == "Final"
    assert s.js("[$('#way-mark').value, $('#way-mark').getAttribute('aria-invalid'), document.activeElement.id]") == ["a/b", "true", "way-mark"]
    s.js(put("#way-mark", "trip "))                                                                                  # the folder that is open
    s.wait("Ways.wrong?.key === 'way.mark_above'")
    assert ("The open folder has that name, or one above it" if en else "A pasta aberta tem esse nome, ou uma acima dela") in text(s, line + " #way-wrong") and s.js("Ways.way.mark") == "Final"
    s.wait("Ways.info?.names?.marker === 'Final'")
    s.js(put("#way-mark", "Nowhere"))
    s.wait("Ways.way?.mark === 'Nowhere'")
    s.wait(READY)
    assert s.js("Convert.plan.todo") == 0 and "Nowhere" in text(s, line)
    s.js("$('#way-mark-usual').click()")
    s.wait("Ways.mark === '' && Ways.info?.names?.marker === '_EXPORT'")
    s.wait(READY)
    assert "mark" not in s.js("Convert.plan.way || {}")
    s.js("Ways.reset(); Convert.render()")


@pytest.fixture(scope="module")
def with_kit(tmp_path_factory):
    """A window with a jxl-photo folder of its own, whose menu can be told another name."""
    from gui import toolkit
    d = tmp_path_factory.mktemp("kit")
    for f in ("Trip/Final/a.tif", "Trip/Final/b.tif", "Trip/RAW/c.tif"):
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(d / f, noisy(), photometric="rgb", software="Capture One", iccprofile=WIDE)
    (d / "kit").mkdir(), (d / "data").mkdir()
    copy_scripts(d / "kit")
    (d / "data" / "settings.json").write_text(json.dumps({"toolkit": str(d / "kit")}), "utf-8")
    with drive.Session([d / "Trip"], data=d / "data", size=(1200, 860), env={"JXLPHOTO_SETTINGS": "", "JXLGUI_PRESETS": "beside"}) as s:
        s.kit = d / "kit" / toolkit.CONFIG
        s.wait("App.photos?.done && App.about")
        s.js("App.state.settings.hinted = true; go('convert')")
        s.wait(READY)
        yield s


@LANGS
def test_the_menu_has_another_name_by_now(with_kit, lang):
    """The first press is refused, and the page has the new name before a second one can be made."""
    s, en, kit = with_kit, lang == "en", with_kit.kit
    kit.write_text('{"export_marker": "Final"}', "utf-8")
    fresh(s, "masters", lang)
    s.js("Ways.pick(6)")
    s.wait("Convert.plan?.way?.n === 6 && !Convert.waiting && Ways.info?.names?.marker === 'Final'")
    assert s.js("Convert.plan.todo") == 2 and "(Final)" in text(s, "#way-said")
    kit.write_text('{"export_marker": "RAW"}', "utf-8")
    s.js("$('#cv-go').click()")
    s.wait("$('#cv-other') && !Convert.waiting")
    assert not s.js("Convert.run") and s.js("Convert.plan.marker") == "RAW"
    assert ("the export folders are called RAW in the menu now" if en else "as pastas de exportação agora se chamam RAW no menu") in text(s, "#cv-other")
    said = text(s, "#cv-panel")
    assert ("not in a folder RAW" if en else "não estão em pastas RAW") in said and "Final" not in text(s, "#cv-panel .left-out") and "(RAW)" in text(s, "#way-said")
    s.wait("Ways.info?.names?.marker === 'RAW' && Ways.info.in === 1")
    # Changed to the name of the folder that is open: no way leads there, and the line says why and asks for another one.
    kit.write_text('{"export_marker": "Trip"}', "utf-8")
    s.js("Convert.refresh()")
    s.wait("!Ways.way && !Convert.waiting && Convert.plan && !Convert.plan.way && Ways.info?.names?.marker === 'Trip'")
    s.js("$('#toast').hidden = true; Ways.open = true; Convert.where()")
    line = ".way:has([data-line=export])"
    assert s.js("$('.way [data-line=export]').disabled") and ("The open folder has that name" if en else "A pasta aberta tem esse nome") in text(s, line) and s.js("!!$('#way-mark')")
    s.js(put("#way-mark", "Final"))
    s.wait("Convert.plan?.way?.mark === 'Final' && !Convert.waiting")
    assert s.js("Convert.plan.todo") == 2
    s.js("Ways.reset(); Convert.render()")
    s.wait(READY)


def test_what_goes_outside_is_never_folded_away(page):
    s = page
    fresh(s, "masters")
    line = lambda i, **k: {"in": "├ ", "name": f"d{i}\\", "n": 1, "new": 0, "fresh": False, "whole": False, "out": False, **k}
    l = [line(n) for n in range(20)] + [line(20, name="E:\\Fotos\\", whole=True, out=True, n=0), line(21, name="16B_JXL\\", new=9, out=True)]
    s.js(f"Convert.plan = {{ ...Convert.plan, tree: {json.dumps(l)} }}; Convert.paint()")
    said = text(s, "#cv-panel .tree")
    assert "16B_JXL" in said and "E:\\Fotos" in said and "d4" in said and "d5" not in said and "15 more folders" in said
    s.js("Convert.render()")
    s.wait(READY)


def test_with_photos_in_an_export_folder_nothing_is_asked(page):
    s = page
    s.js("language('en')")
    recent(s, "Plain")
    s.js("go('convert')")
    s.wait(READY)
    s.wait("Ways.info?.in === 1")
    s.js("Ways.open = true; Convert.where()")
    assert text(s, ".mark-name").split() == ["_EXPORT", "Another", "name…"] and s.js("$('#way-mark')") is None
    recent(s, "Trip")
    s.js("go('convert')")
    s.wait(READY)


def test_other_photos_begin_as_usual(page):
    s = page
    fresh(s, "srgb")
    choose(s, "Convert.set('turned', 'upright')"), choose(s, "Convert.opts.tiff.preview = 'no'; Ways.mark = 'Final'; Convert.mine = 'own_1_1_1'")
    recent(s, "Plain")
    assert s.js("[Convert.opts.srgb.turned, Convert.opts.tiff.preview, Ways.mark, Convert.mine]") == ["", "", "", None]
    recent(s, "Trip")
    s.js("go('convert')")
    s.wait(READY)


@LANGS
def test_a_scan_can_be_missed(page, lang):
    s, en = page, lang == "en"
    fresh(s, "masters", lang)
    s.js("go('photos')")
    said = text(s, "#found")
    assert ("1 TIFF is a film scan" if en else "1 TIFF é uma digitalização de filme") in said and ("2 other TIFFs name no camera." if en else "Outros 2 TIFFs não dizem a câmera.") in said
    s.js("go('convert')")
    s.wait(READY)
    assert ("2 TIFFs name no camera. If they are film scans, open them by themselves and choose distance 0" if en else "2 TIFFs não dizem a câmera. Se forem digitalizações de filme, abra só eles e escolha a distância 0") in text(s, "#cv-panel")
    choose(s, "Convert.set('d', 0)")
    assert ("name no camera" if en else "não dizem a câmera") not in text(s, "#cv-panel")                             # nothing would be lost
    recent(s, "Film")
    s.js("go('photos')")
    said = text(s, "#found")
    assert ("A scan made with a camera is not counted here." if en else "Uma digitalização feita com câmera não entra nesta conta.") in said and ("other TIFF" if en else "Outro") not in said
    recent(s, "Trip")
    s.js("go('convert')")
    s.wait(READY)


@pytest.mark.parametrize("w,h,large", [(1000, 640, 1), (860, 640, 1), (1200, 860, 2)])
@LANGS
def test_nothing_runs_out_of_the_page(page, lang, w, h, large):
    s = page
    s.resize(w, h)
    try:
        for task in ("phone", "srgb", "masters"):
            fresh(s, task, lang)
            s.js(f"document.documentElement.style.setProperty('--t', {large})")
            if task != "masters":
                choose(s, "Convert.set('sharpen', 'own_10_300_50'); Convert.set('format', 'jpeg'); Convert.set('turned', 'upright')")
            s.wait("Ways.info?.names?.marker")
            s.js("Ways.open = true; Convert.where()")
            assert s.js("$$('#cv .sharp').every(x => $$('*', x).every(y => y.getBoundingClientRect().right <= x.closest('.ctl').getBoundingClientRect().right + .5))"), (task, "sharpening")
            wide = s.js("(b => $$('.lines, .lines *', b).filter(x => !x.closest('select')).filter(x => x.checkVisibility() && x.getBoundingClientRect().right > b.getBoundingClientRect().right + 1).map(x => x.id || x.className || x.nodeName).slice(0, 5))($('#cv'))")
            assert wide == [], (task, wide)
            assert s.js("document.documentElement.scrollWidth <= innerWidth")
    finally:
        s.js("document.documentElement.style.removeProperty('--t'); Ways.reset(); Convert.render()")
        s.resize(1200, 860)
