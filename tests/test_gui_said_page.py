"""What the menu has set, as somebody reads it (gui/web/said.js): Convert's panel, a preset's card, the pages where
a routine or a list is made, and the part of Settings; both languages, a small window, the keyboard."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from test_gui_options import DEC, ENC, REC, folder
from test_gui_today import job, write_list

from _kept_bytecode import copy_scripts  # noqa: E402
from gui import paths, shell, toolkit
from gui.dev import drive

pytestmark = pytest.mark.skipif(not shell.EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs Edge and the tools")
READY = "Convert.plan && !Convert.waiting && !Convert.plan.reading && !Convert.plan.looking && Convert.plan.task === Convert.task && App.photos.done"
SET = {ENC: {"SCAN_SCOPE": "raw", "MULTIPAGE_TIFF_MODE": "ignore", "CJXL_TIMEOUT": 1200, "OVERWRITE": True, "CONVERTED_JXL_FOLDER": "Prontos"}, REC: {"CJXL_BUFFERING": 2}, DEC: {"DEPTH_POLICY": "force16"}}


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    d = tmp_path_factory.mktemp("said")
    t, k = folder(d), d / "kit"
    k.mkdir(), (d / "data").mkdir()
    copy_scripts(k)
    write_list(k / "m.csv", [(t, "", 1, "tiff2jxl")], ("Source", "Destination", "Mode", "Direction"))
    m = job("tiff", "jxl", k / "m.csv", "jxl_tiff_encoder", last_distance=0.1)
    (k / toolkit.CONFIG).write_text(json.dumps({"presets": {"MASTERS": m, "SHARE": {**m, "last_advanced_options": {"sync": True, "strip": True}, "last_expert_flags": "--distance 0.3"}}}), "utf-8")
    (d / "data" / "settings.json").write_text(json.dumps({"toolkit": str(k)}), "utf-8")
    f = d / "set.json"
    with drive.Session([t], data=d / "data", size=(1200, 860), env={"JXLPHOTO_SETTINGS": str(f)}) as s:
        s.file = f
        s.wait("App.photos?.done && App.about && Today.s?.presets.length", 60)
        s.js("App.state.settings.hinted = true; go('convert')")
        s.wait(READY)
        yield s
        assert not [x for x in s.log if "409" not in x and "status of 400" not in x], s.log


def text(s, css):
    return s.js(f"$({json.dumps(css)})?.innerText ?? ''").replace("\u00a0", " ")


def test_nothing_is_set(page):
    s = page
    assert not s.js("!!$('#cv-menu') || !!$('#cv-damaged')")
    s.js("Settings.open('menu')")
    s.wait("Said.s?.own")
    assert text(s, "#menu-box").startswith("Nothing is changed there.") or text(s, "#menu-box").startswith("Nada foi mudado lá.")
    assert s.js("$$('#menu-box [data-of]').length") == 1 and not s.js("!!$('#menu-box [data-file]')")
    s.js("go('today')")
    assert not s.js("!!$('#td-also') && Today.pick === 'MASTERS' || !!$('#td-menu')")
    s.js("go('convert')")


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_changed_while_the_page_is_open(page, lang):
    """The press starts nothing and says why, and the panel has the sentences with the number of photos."""
    s = page
    s.file.unlink(missing_ok=True)
    s.js(f"language('{lang}'); go('photos'); go('convert')")
    s.wait(READY)
    assert not s.js("!!$('#cv-menu')")
    s.file.write_text(json.dumps(SET), "utf-8")
    s.js("Convert.press()")
    s.wait(f"Convert.other_now && {READY}", 60)
    assert ("what is set in the menu" if lang == "en" else "o que está ajustado no menu") in text(s, "#cv-other") and not s.js("!!Convert.run")
    said = text(s, "#cv-menu")
    for x in (("Set in the menu, and it counts here too:", "only scans straight from the scanner stay without loss; finished ones are made like the other photos (1 photo here)", "(1 photo here)") if lang == "en" else
              ("Ajustado no menu, e vale aqui também:", "só as digitalizações direto do scanner ficam sem perdas; as finalizadas são feitas como as outras fotos (1 foto aqui)", "só a primeira página")):
        assert x in said, said
    assert s.js("$$('#cv-menu li').length") == 2 and "undefined" not in said and "mn." not in said
    s.js("$('#cv-menu .link').click()")
    s.wait("App.screen === 'settings' && Said.s?.own?.changed.length && !Today.s.reading", 60)
    s.wait("$('#st-nav [data-to=menu]').classList.contains('on')")


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_the_part_of_settings(page, lang):
    s = page
    s.file.write_text(json.dumps(SET), "utf-8")
    s.js(f"language('{lang}'); go('photos'); Settings.open('menu')")
    s.wait("Said.s?.own?.changed.length === 6 && !Today.s.reading", 60)
    s.js("new Promise(r => setTimeout(r, 400))")
    assert s.js("$$('#menu-box [data-set]').map(x => x.dataset.set)") == ["SCAN_SCOPE", "MULTIPAGE_TIFF_MODE", "DEPTH_POLICY", "CONVERTED_JXL_FOLDER"]
    box = text(s, "#menu-box")
    for x in (("usually all", "In the menu: SCAN_SCOPE, TIFF → JXL", "And 2 more that change only the speed or the waiting", "The file also names OVERWRITE.", "press 9 and then 2") if lang == "en" else
              ("normalmente all", "No menu: SCAN_SCOPE, TIFF → JXL", "E mais 2 que só mudam a velocidade ou a espera", "O arquivo cita também OVERWRITE.", "aperte 9 e depois 2")):
        assert x in box, box
    assert str(s.file) in box and "mn." not in box and s.js("$$('#menu-box [data-of]').length") == 1      # (one file for both: said once)
    s.resize(860, 640)
    assert s.js("$('#st').scrollWidth <= $('#st').clientWidth") and s.js("$$('#menu-box .out').every(x => x.scrollWidth <= x.clientWidth + 1)")
    s.resize(1200, 860)


@pytest.mark.parametrize("lang", ["en", "pt"])
def test_a_card_a_list_and_a_routine(page, lang):
    s = page
    s.file.write_text(json.dumps(SET), "utf-8")
    s.js(f"language('{lang}'); go('today'); refresh()")
    s.wait("!Today.s.reading && Today.s.menu?.changed.length === 6 && Today.s.presets.every(p => p.also)", 60)
    s.js("Today.pick = 'SHARE'; Today.render()")
    own = ("the JXLs hold no camera data, no date and no captions", "typed by hand: --distance 0.3") if lang == "en" else ("os JXLs ficam sem dados da câmera, sem data e sem legendas", "digitado à mão: --distance 0.3")
    assert all(x in text(s, "#td-also") for x in own) and s.js("$$('#td-menu li').length") == 2
    assert ("4 more settings of the menu" if lang == "en" else "4 ajustes a mais, do menu") in text(s, "[data-preset=SHARE]") and ("2 more" if lang == "en" else "2 ajustes") in text(s, "[data-preset=MASTERS]")
    s.js("Lists.go('SHARE')")
    s.wait("App.screen === 'lists' && Lists.d?.base && !Lists.s.doing", 60)
    assert all(x in text(s, "#ls") for x in own) and s.js("!!$('#ls-menu')")
    s.js("go('today'); Make.show(true); window.wasMake = Make.s; Make.s = { ...Make.s, draft: { source: 'D:\\\\x', name: 'x', place: 'D:\\\\', beside: true, d: 0.1, count: { scanned: true, tiff: 1, jpeg: 0, png: 0, jxl: 0, folders: 1 }, scans: { n: 0 }, parts: [{ k: 'masters', on: true, s: 'new', folder: 'D:\\\\y', name: 'y' }, { k: 'pack', on: false, s: 'new', folder: 'D:\\\\z', name: 'z' }, { k: 'phone', on: false, s: 'new', folder: 'D:\\\\w', name: 'w' }] } }; Today.render()")
    assert s.js("$$('#mk-menu li').length") == 2
    s.js("Make.s = wasMake; Make.open = false; Today.render()")


def test_a_folder_with_a_file_of_its_own(page):
    """Sync's jxl-photo may go by another file: then both are shown, each with its own."""
    s = page
    s.js("go('photos'); Settings.open('menu')")
    s.wait("Said.s?.own && !Today.s.reading", 60)
    # Set and read in one breath: the answer of Settings.open may still come, and draws the box anew.
    of, said = s.js("Said.s.sync = { ...Said.s.own, file: 'D:\\\\kit\\\\.jxl_script_settings.json', changed: [], said: [], ignored: [] }; Said.box(); "
                    "[$$('#menu-box [data-of]').map(x => x.dataset.of), $('[data-of=sync]')?.innerText ?? '']")
    assert of == ["own", "sync"] and ("Nothing is changed there." in said or "Nada foi mudado lá." in said)


def test_a_file_that_cannot_be_read(page):
    s = page
    s.js("language('en'); go('convert')")
    s.file.write_text('{"jxl_tiff_enc', "utf-8")
    s.js("Convert.refresh()")
    s.wait(f"App.about.menu.damaged && {READY}", 60)
    assert "can't be read" in text(s, "#cv-damaged") and not s.js("!!$('#cv-menu')")


def test_settings_opened_before_the_scripts_have_answered(page):
    """That they could not be started is said only when they answered so."""
    s = page
    busy, said = s.js("language('en'); go('settings'); window.was = App.about; App.about = null; Said.s = { own: null, sync: null, folder: '' }; Said.box(); "
                      "[!!$('#menu-box .busy'), $('#menu-box').innerText]")              # (in one breath: the answer to go('settings') draws it anew)
    assert busy and "could not be started" not in said
    s.js("emit('about', window.was)")
    s.wait("Said.s.own && $('#menu-box [data-of=own]')", 20)
    assert "could not be started" in s.js("window.was = App.about; App.about = { ...App.about, menu: null, broken: true }; Said.s = { own: null, sync: null, folder: '' }; Said.box(); $('#menu-box').innerText")
    s.js("App.about = window.was; Said.load(); go('convert')")
    s.wait("Said.s.own")


def test_the_hint_in_the_bar_of_compare_is_whole_or_not_there(page):
    s = page
    s.js("go('compare'); Compare.open(App.photos.items[0].id)")
    s.wait("Compare.photo && !Compare.opening && Compare.view.ready", 90)
    seen = 0
    try:
        for wide in (1310, 1440, 1560, 1640, 1900):
            s.resize(wide, 900)
            for lang in ("en", "pt", "ja"):
                for how in ("hold", "split"):
                    s.js(f"language('{lang}'); Compare.mode('{how}'); new Promise(r => setTimeout(r, 120))")
                    whole, there = s.js("(() => { const h = $('#hint'); return [h.scrollWidth <= h.clientWidth + 1, getComputedStyle(h).visibility === 'visible' && !!h.textContent]; })()")
                    assert whole or not there, (wide, lang, how)
                    seen += there
        assert seen > 6                                                     # and it is there where it fits
    finally:
        s.resize(1200, 860)
        s.js("language('en'); Compare.mode('hold'); go('convert')")
