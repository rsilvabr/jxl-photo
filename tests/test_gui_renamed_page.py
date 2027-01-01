"""The box behind "Write down the new name" (web/renamed.js), in a headless browser: the
question says what is written, "Not now" writes nothing, a press ends with what came of
it, and the three pages have the same link. The library is that of test_gui_renamed.py."""
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

import gui_aside_helper as h  # noqa: E402
from gui import paths  # noqa: E402
from gui.dev import drive as browser  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402
from test_b2_renamed_records import snap  # noqa: E402
from test_gui_renamed import NEW, OLD, PLACES, lists, place  # noqa: E402,F401

pytestmark = pytest.mark.skipif(os.name != "nt" or not EdgeShell.find_browser() or not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs a browser and the tools")
SHOTS = os.environ.get("JXLGUI_SHOTS_RENAMED")


@pytest.fixture
def page(place, tmp_path, request):  # noqa: F811
    lang, theme, size = getattr(request, "param", ("en", "dark", (1200, 800)))
    for d in PLACES:
        shutil.rmtree(place.top / d, ignore_errors=True)
        shutil.copytree(place.ready / d, place.top / d)
    for d in PLACES:
        os.rename(place.top / d / OLD, place.top / d / NEW)
    lists(place.kit, place.top, NEW)
    h._tif(place.top / "TIFFs" / NEW / "day 1" / "k1.tif", 77, days=9)     # saved again, its date as before
    data = tmp_path / "data"
    data.mkdir()
    (data / "settings.json").write_text(json.dumps({"toolkit": str(place.kit), "lang": lang, "theme": theme, "hinted": True}), "utf-8")
    with browser.Session(data=data, size=size, env={"JXLPHOTO_LOG_DIR": str(tmp_path / "logs")}) as s:
        s.top, s.name = place.top, f"{lang}_{theme}_{size[0]}"
        s.wait("Today.s && !Today.s.reading && Today.s.presets.length === 3")
        yield s
        assert not [x for x in s.log if "400" not in x and "409" not in x], s.log


def shot(s, what):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        s.shot(os.path.join(SHOTS, f"{what}_{s.name}.png"))


def box(s):
    return s.js("document.querySelector('#renamed').open ? document.querySelector('#renamed').innerText : ''")


def click(s, css):
    s.js(f"document.querySelector({json.dumps(css)}).click()")


def look(s, name):
    s.js(f"go('today'); Today.pick = {json.dumps(name)}; Today.look([{json.dumps(name)}])()")
    s.wait(f"!Today.s.busy && Today.s.results[{json.dumps(name)}]", 120)


SIZES = [("en", "dark", (1200, 800)), ("pt", "light", (860, 640)), ("pt", "dark", (1900, 1000))]


@pytest.mark.parametrize("page", SIZES, indirect=True, ids=["en", "pt narrow", "pt wide"])
def test_from_sync_to_its_end(page):
    s, pt = page, page.name.startswith("pt")
    look(s, "MASTERS")
    s.wait("document.querySelector('#td-panel [data-renamed=sync]')")
    assert s.js("document.querySelectorAll('[data-renamed]').length") == 1
    shot(s, "1_sync")
    before = snap(s.top)
    click(s, "[data-renamed=sync]")
    said = box(s)
    assert ("Os masters de 3 fotos dizem outra pasta" in said and "Um backup vê esses masters como mudados" in said) if pt else \
        ("The masters of 3 photos name another folder" in said and "A backup sees these masters as changed" in said)
    assert s.js("document.activeElement.id") == "rn-not"             # the Enter key says no
    shot(s, "2_question")
    click(s, "#rn-not")
    assert not box(s) and snap(s.top) == before and s.js("Renamed.job") is None
    click(s, "[data-renamed=sync]")
    click(s, "#rn-go")
    s.wait("Renamed.job")
    shot(s, "3_work")
    s.wait("Renamed.s.end", 120)
    said = box(s)
    assert ("Os masters de 3 fotos dizem a pasta" if pt else "The masters of 3 photos name the folder") in said and not s.js("document.querySelectorAll('#renamed details').length")
    shot(s, "4_end")
    click(s, "#rn-close")
    s.wait("!Renamed.s.end")
    assert not box(s)
    s.wait("!Today.s.busy && !Today.s.results.MASTERS.skip_moved", 120)       # it has looked again
    assert not s.js("document.querySelectorAll('[data-renamed]').length")


@pytest.mark.parametrize("page", [("en", "light", (1200, 800))], indirect=True)
def test_one_that_was_saved_again_is_named(page):
    s = page
    look(s, "KEPT")
    n = s.js("Today.s.results.KEPT.skip_moved")
    assert n == 2                                                    # (the run itself refuses the third)
    click(s, "[data-renamed=sync]")
    click(s, "#rn-go")
    s.wait("Renamed.s.end", 120)
    assert s.js("Renamed.s.end.n") == {"mended": 2, "other_bytes": 1} and "1 was left alone" in box(s)
    s.js("document.querySelector('#renamed details').open = true")
    assert "k1.tif" in box(s)
    shot(s, "5_saved_again")


def test_the_two_other_pages_have_it(page):
    s = page
    s.js("go('aside')")
    s.wait("Aside.s.offers?.length && !Aside.s.looking && !Aside.s.kit.reading")
    s.js("Aside.ticks.set('MASTERS', new Set([0, 1])); Aside.send({ do: 'look', of: Aside.of().filter(x => x.name === 'MASTERS') })()")
    s.wait("Aside.s.look && !Aside.job", 120)
    assert s.js("document.querySelector('[data-line=other_place] [data-renamed=aside]') !== null")
    shot(s, "6_aside")
    click(s, "[data-renamed=aside]")
    assert "The masters of 3 photos" in box(s)
    s.js("document.querySelector('#renamed').dispatchEvent(new Event('cancel', { cancelable: true }))")      # Esc
    assert not box(s)


def test_convert_has_it_too(place, tmp_path):  # noqa: F811
    for d in PLACES:
        shutil.rmtree(place.top / d, ignore_errors=True)
        shutil.copytree(place.ready / d, place.top / d)
    os.rename(place.top / "TIFFs" / OLD, place.top / "TIFFs" / NEW)
    src = place.top / "TIFFs" / NEW / "day 1"
    out = src.with_name("day 1 - JXL masters")               # the folder Convert proposes
    shutil.copytree(place.top / "JXLs" / OLD / "day 1", out)
    data = tmp_path / "data"
    data.mkdir()
    (data / "settings.json").write_text(json.dumps({"lang": "pt", "theme": "dark", "hinted": True}), "utf-8")
    with browser.Session([str(src)], data=data, size=(1200, 800)) as s:
        s.name = "pt_dark_1200"
        s.wait("App.photos?.done")
        s.js("go('convert')")
        s.wait("document.querySelector('[data-renamed=convert]')", 60)
        shot(s, "7_convert")
        before = snap(out)
        click(s, "[data-renamed=convert]")
        assert "Os masters de 2 fotos" in box(s)
        click(s, "#rn-go")
        s.wait("Renamed.s.end", 120)
        assert s.js("Renamed.s.end.n") == {"mended": 2} and all(snap(out)[k][0] != before[k][0] for k in before)
        s.wait("!document.querySelector('[data-renamed=convert]')", 60)      # the plan was made anew: they count as there now
        shot(s, "8_convert_after")
        assert not [x for x in s.log if "400" not in x and "409" not in x], s.log
