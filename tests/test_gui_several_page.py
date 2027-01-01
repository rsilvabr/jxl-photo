"""The grid on the page of Compare (web/several.js): "Several", key V."""
import json
import random
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from test_gui_deeper import night, picture, write
from test_gui_light import browser, needs

from gui.dev import drive

pytestmark = [needs, browser]
V, B = "Several.v", "$('#several')"


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    d = tmp_path_factory.mktemp("in")
    write(d / "night.tif", night())
    write(d / "day.tif", picture(1, light=0.7, noise=300, w=1600, h=1200))
    write(d / "tiny.tif", picture(2, w=90, h=60))
    from PIL import Image
    Image.fromarray((picture(3, w=800, h=600) >> 8).astype("uint8")).save(d / "z.jpg", quality=92)
    with drive.Session([d], data=tmp_path_factory.mktemp("data"), size=(1440, 900)) as s:
        s.wait("App.photos?.done && App.about", 60)
        s.js("$('#set-ahead [data-v=always]').click()")                       # the tests wait for every distance; on a busy computer "auto" makes none ahead
        s.wait("App.ahead.choice === 'always'", 10)
        s.js("language('en'); App.state.settings.hinted = true")
        yield s
        assert not [x for x in s.log if "409" not in x], s.log


def opened(s, name, push="", verdict=False):
    s.resize(1440, 900)
    s.js(f"language('en'); $('#toast').hidden = true; if (Several.on) Compare.mode('hold'); Compare.setPush(''); Compare.up = 'e'; Compare.jpegs = null; go('compare'); App.kinds = new Set(App.photos.items.map(i => i.kind)); Compare.open(App.photos.items.find(i => i.name === '{name}').id)")
    s.wait(f"Compare.photo?.name === '{name}' && !Compare.opening && Compare.view.ready", 120)
    if verdict:
        s.wait("Compare.r?.score != null", 120)
    s.js(f"Compare.choose(Compare.kindNow === 'jpeg' ? 1 : 0.1); Compare.view.fit(false); Compare.setPush('{push}')")


def grid(s):
    s.key("v")
    s.wait("Several.on", 5)
    s.wait(f"{V}.ready && !Compare.hunting", 120)
    s.wait(f"!{V}.anim && {V}.ready", 60)


names = lambda s: s.js("$$('#several .cell button').map(b => [...b.children].slice(0, 3).map(x => x.textContent))")


def test_v_shows_them_and_h_leads_back(page):
    s = page
    opened(s, "night.tif", verdict=True)
    assert s.js(f"{B}.hidden && $('#gl2').width") == 300                    # nothing of it was made before (a canvas is 300 wide by itself)
    grid(s)
    n = names(s)
    assert [x[0] for x in n] == ["Original", "JXL 0.05", "JXL 0.1", "JXL 0.3", "JXL 0.5", "JXL 1", "JXL 2", "JPEG 100"] and not any(x[1] for x in n)
    assert s.js(f"[{V}.scale, $('#modes .on').dataset.mode, $('#view').offsetParent, $('.cell.now b').textContent, document.activeElement.id]") == [2, "many", None, "JXL 0.1", "gl2"]
    w = s.js("Compare.r.worst[0]")
    x, y, pw, ph = s.js(f"[{V}.x, {V}.y, {V}.w / 4, {V}.h / 4]")
    assert abs(x - max(pw, min(1600 - pw, w[0]))) < 2 and abs(y - max(ph, min(1200 - ph, w[1]))) < 2      # where a loss shows first, as near as the edge allows
    s.wait("Several.v.list.every(q => q.d == null || Compare.measured(q.d))", 120)
    s.wait("$$('#several .cell').every(c => $('.spin', c).hidden)", 60)
    assert all(x[2] and "≈" not in x[2] for x in names(s))
    at = s.js(f"{V}.pan(40, 30); [{V}.x, {V}.y, {V}.scale]")
    s.key("h")
    s.wait("Compare.view.ready && !Several.on", 60)
    assert s.js("[Compare.view.x, Compare.view.y, Compare.view.scale]") == pytest.approx(at, abs=1) and s.js("!$('#view').hidden && $('#nav').parentNode.id") == "view"
    at = s.js("Compare.view.zoomTo(1, undefined, undefined, 0); [Compare.view.x, Compare.view.y]")
    grid(s)                                                                # not the whole photo any more: it stays where it was
    assert s.js(f"{V}.scale") == 1 and s.js(f"[{V}.x, {V}.y]") == pytest.approx(at, abs=1)


def test_it_is_off_after_the_folder(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    s.click("#scope [data-scope=folder]")
    s.wait("Compare.scope === 'folder' && !Several.on")
    s.click("#scope [data-scope=photo]")
    s.wait("Compare.scope === 'photo' && Compare.view.ready", 60)
    assert s.js("[Several.on, $$('#modes .on').map(b => b.dataset.mode), Compare.view.mode]") == [False, ["hold"], "hold"]
    grid(s)
    assert s.js("$('#modes .on').dataset.mode") == "many"
    s.key("h")


@pytest.mark.parametrize("large", ["false", "true"])
def test_the_tools_of_the_difference_fit(page, large):
    s, over = page, []
    opened(s, "night.tif")
    try:
        s.js(f"textSize({large}); Compare.mode('diff')")
        for size in ((860, 640), (960, 700), (1000, 640), (1100, 760), (1200, 800), (1300, 800), (1301, 800), (1440, 900), (1500, 900), (1501, 900), (1920, 1080)):
            s.resize(*size)
            for lang in ("en", "pt", "ja"):
                for lens in ("map", "raw"):
                    s.js(f"language('{lang}'); $('#lens [data-lens={lens}]').click()")
                    time.sleep(0.05)
                    out = s.js("(() => { const b = $('#bar').getBoundingClientRect(); return $$('#bar > *').filter(x => x.offsetParent && x.getBoundingClientRect().width && x.getBoundingClientRect().right > b.right + 1).map(x => [x.id || x.className, Math.round(x.getBoundingClientRect().right - b.right)]); })()")
                    if out:
                        over.append((size, lang, lens, out))
        assert not over, "\n".join(map(str, over))
    finally:
        s.resize(1440, 900)
        s.js("textSize(false); language('en'); $('#lens [data-lens=map]').click(); Compare.mode('hold')")


def test_how_bright_is_said_on_each(page):
    s = page
    opened(s, "night.tif", "e4")
    grid(s)
    n = names(s)
    assert [x[:2] for x in n[:3]] == [["Original", "as it is"], ["Original", "+4 stops"], ["JXL 0.05", "+4 stops"]] and all(x[1] == "+4 stops" for x in n[1:])
    assert s.js("$('#pushed').hidden") and s.js(f"{V}.burnt") < 0.17                # (gui/places.py: a sixth at the most)
    hard = s.js("Compare.photo.hard.e4[0]")
    assert abs(s.js(f"{V}.x") - hard[0]) <= 120 and abs(s.js(f"{V}.y") - hard[1]) <= 120
    s.js("language('pt')")
    assert [x[1] for x in names(s)[:2]] == ["sem clarear", "+4 stops"] and names(s)[2][0] == "JXL 0,05"
    s.js("language('en'); Compare.setPush('e4s')")
    s.wait(f"{V}.ready", 60)
    assert names(s)[1][1] == "+4 stops · Shadows"
    colours = s.js("[...new Set($$('#several .cell').map(c => c.classList.contains('jxl') + ' ' + getComputedStyle($('button', c)).color))].sort()")
    assert colours == ["false rgb(255, 255, 255)", "true rgb(247, 171, 69)"]
    s.js("Compare.setPush('')")
    assert not any(x[1] for x in names(s)) and len(names(s)) == 8          # without a push "as it is" says nothing


def pane(s, i):
    return s.js(f"(() => {{ const [a, b] = {V}.at({i}), k = devicePixelRatio, r = $('#gl2').getBoundingClientRect(); return [r.x + (a + {V}.w / 2) / k, r.y + (b + {V}.h / 3) / k]; }})()")


def test_a_click_chooses_and_a_hold_shows_the_original(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    x, y = pane(s, 4)
    s.down(x, y)
    s.up(x, y)
    s.wait("Compare.d === 0.5", 5)
    assert s.js("$('.cell.now b').textContent") == "JXL 0.5" and s.js("$('#ladder .on').dataset.d") == "0.5"
    s.wait(f"{V}.ready", 60)
    s.down(x, y)
    s.wait("$$('.cell.orig').length === 1", 5)
    assert names(s)[4][0] == "Original" and s.js(f"{V}.list.map((_, i) => {V}.orig(i)).indexOf(true)") == 4
    s.up(x, y)
    s.wait("!$('.cell.orig')", 5)
    assert s.js("Compare.d") == 0.5                                        # a hold is no click
    s.key(" ", up=False)
    assert s.js(f"{V}.list.every((_, i) => {V}.orig(i))")
    s.key(" ", down=False)
    s.wait("!$('.cell.orig')", 5)
    at = s.js(f"{V}.x")
    s.down(x, y)
    s.move(x - 60, y, held=True)
    s.up(x - 60, y)
    assert abs(s.js(f"{V}.x") - at - 30) < 2 and s.js("Compare.d") == 0.5   # a drag moves all, and chooses nothing
    o = pane(s, 0)
    s.down(*o)
    s.up(*o)
    assert s.js("Compare.d") == 0.5


def shown(s, i):
    """What stands on the screen in one picture, as numbers."""
    return s.js(f"(() => {{ const v = {V}; v._render(); const gl = v.gl, [a, b] = v.at({i}), p = new Uint8Array(v.w * v.h * 4); gl.readPixels(a, v.c.height - b - v.h, v.w, v.h, gl.RGBA, gl.UNSIGNED_BYTE, p); let h = 0; for (let j = 0; j < p.length; j++) h = (h * 31 + p[j]) | 0; return h; }})()")


def test_two_hundred_presses_leave_the_right_pictures(page):
    """Any keys, clicks, zooms and photos: at the end each picture is what it is when it is made anew."""
    s, r = page, random.Random(5)
    opened(s, "night.tif", verdict=True)
    s.wait("Compare.stops.every(d => Compare.measured(d))", 240)
    s.js("Compare.choose(0.3)")
    grid(s)
    for n in range(200):
        do = r.choice(["key"] * 6 + ["pan"] * 4 + ["pick", "zoom", "zoom", "other", "page"])
        if do == "key":
            s.js(f"document.body.dispatchEvent(new KeyboardEvent('keydown', {{ key: '{r.choice('ppp12[]ovh')}', shiftKey: {r.choice(('true', 'false'))}, bubbles: true }}))")
        elif do == "pan":
            s.js(f"if (Several.on) {V}.pan({r.randint(-300, 300)}, {r.randint(-200, 200)})")
        elif do == "pick":
            s.js(f"if (Several.on) Several.pick({r.randint(0, 8)})")
        elif do == "zoom":
            s.js(f"Compare.photo && Compare.eye.zoomTo({r.choice((0.5, 1, 1.4, 2, 3))}, undefined, undefined, 0)")
        elif do == "other" and r.random() < 0.3:
            s.js(f"Compare.other({r.choice((-1, 1))})")
        elif do == "page" and r.random() < 0.3:
            s.js("go('convert'); go('compare')")
        time.sleep(r.random() * 0.05)
    s.js("Compare.open(App.photos.items.find(i => i.name === 'night.tif').id)")
    s.wait("Compare.photo?.name === 'night.tif' && !Compare.opening", 60)
    s.js("Compare.mode('hold'); Compare.view.latch(false); Compare.setPush('e4'); Compare.choose(0.1)")
    grid(s)
    s.js(f"{V}.latched = false; {V}._which(); {V}.fitting = false; {V}.fly(620, 480, 2, 0)")
    time.sleep(0.4)
    s.wait(f"{V}.ready", 60)
    s.wait("Several.v.list.every(q => q.d == null || Compare.results.get(Compare.key(q.d))?.size)", 120)
    time.sleep(1)
    s.js("Several.joined = []; Several.renew()")                          # (0.1 is one of the set; another one may have joined on the way)
    s.wait(f"{V}.ready", 60)
    where = lambda: s.js(f"[{V}.x, {V}.y, {V}.scale, {V}.list.map(q => q.which), {V}.latched]")
    at, before = where(), [shown(s, i) for i in range(9)]
    assert len(set(before)) == 9                                           # nine pictures, none twice
    s.js("Compare.mode('hold')")
    s.js(f"{V}._drop(() => true); {V}.photo = null")
    grid(s)
    s.js(f"{V}.fitting = false; {V}.fly(620, 480, 2, 0)")
    time.sleep(0.4)
    s.wait(f"{V}.ready", 60)
    time.sleep(1)
    s.wait(f"{V}.ready", 60)
    assert where() == at and [shown(s, i) for i in range(9)] == before


def test_another_photo_comes_into_the_grid(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    s.js("Compare.other(-1)")                                              # (day.tif lies before it)
    s.wait("Compare.photo?.name === 'day.tif' && Several.on", 60)
    s.wait(f"{V}.photo === Compare.photo && {V}.ready", 60)
    s.js("Compare.open(App.photos.items.find(i => i.name === 'z.jpg').id)")
    s.wait("Compare.photo?.name === 'z.jpg' && Several.on", 60)
    s.wait(f"{V}.ready", 60)
    assert [x[0] for x in names(s)] == ["Original", "JXL 0.5", "JXL 1", "JXL 2", "JXL 5", "JXL 10"]      # a JPEG: its own steps, and no JPEG of it
    s.js("Compare.open(App.photos.items.find(i => i.name === 'tiny.tif').id)")
    s.wait("Compare.photo?.name === 'tiny.tif' && Several.on", 60)
    s.wait(f"{V}.ready", 60)
    s.js("Compare.setScope('folder')")
    s.wait("!Several.on && !$('#sheet').hidden", 10)
    s.js("Compare.setScope('photo')")
    s.wait("Compare.photo && !Compare.opening", 60)


def test_the_resized_copy(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    s.js("Convert.opts.phone.long = 900; Compare.setScope('copy')")
    s.wait("Compare.photo?.copy && Several.on", 90)
    s.wait(f"{V}.ready", 90)
    assert [x[0] for x in names(s)] == ["Original", "JXL 0.05", "JXL 0.1", "JXL 0.3", "JXL 0.5", "JXL 1", "JXL 2"]
    s.js("Compare.setScope('photo')")
    s.wait("Compare.photo && !Compare.photo.copy && !Compare.opening", 60)


def test_the_chosen_distance_joins(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    s.js("Compare.choose(0.35)")
    s.wait(f"{V}.ready", 60)
    assert "JXL 0.35" in [x[0] for x in names(s)] and s.js("$('.cell.now b').textContent") == "JXL 0.35"
    s.js("Compare.choose(0)")                                              # 0 is the original: no picture of its own
    assert "JXL 0" not in [x[0] for x in names(s)] and not s.js("$('.cell.now')")
    s.js("Compare.choose(0.1)")


def test_with_a_push_it_never_ends_in_white(page):
    s = page
    opened(s, "day.tif", "e6", verdict=True)
    s.key("v")
    s.wait("!$('#toast').hidden", 90)
    assert "no place here has much left" in s.js("$('#toast').innerText")  # (nothing dark in it at all)
    s.wait("$('#several-note').innerText.includes('burnt out')", 30)
    s.js("Compare.setPush(''); $('#toast').hidden = true")
    s.wait("$('#several-note').hidden", 30)


def test_far_out_it_says_what_is_missing(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    s.js(f"{V}.fit(false)")
    s.wait(f"{V}.ready", 60)                                               # this photo is small: a part is as good as the whole
    assert s.js("$('#several-note').hidden")


OVER = """(() => { const b = $('#bar').getBoundingClientRect(), a = $('#several').getBoundingClientRect(), out = $$('#bar > *, #bar .seg > *').filter(x => x.offsetParent && x.getBoundingClientRect().right > b.right + 1).map(x => x.id || x.textContent);
        const names = $$('#several .cell button :is(b, em, span)').filter(x => x.scrollWidth > x.clientWidth + 1 && x.clientWidth || x.getBoundingClientRect().right > x.closest('button').getBoundingClientRect().right).map(x => x.textContent);
        const cells = $$('#several .cell').filter(c => { const r = c.getBoundingClientRect(); return r.left < a.left - 1 || r.right > a.right + 1 || r.bottom > a.bottom + 1 || r.top < a.top - 1; }).length;
        return [out, names, cells]; })()"""
ABOUT = "$$('#several .cell').forEach(c => { const x = $('button span', c); if (x && x.textContent && !x.textContent.includes('≈')) { x.textContent = '≈ ' + x.textContent; c.classList.add('about'); } })"


def test_it_fits_everywhere(page):
    """With every picture there. (While one is being made a wheel turns below its size: the test after this one.)"""
    s = page
    opened(s, "night.tif", "e4")
    grid(s)
    try:
        for large in ("false", "true"):
            s.js(f"document.documentElement.classList.toggle('large', {large})")
            for size, least, n in (((860, 640), 200, 6), ((960, 700), 185, 6), ((1200, 800), 200, 9), ((1440, 900), 300, 9), ((2560, 1440), 600, 9)):
                s.resize(*size)
                for lang in ("en", "pt", "ja"):
                    for how in ("e4", "e6s", "s"):
                        s.js(f"language('{lang}'); Compare.setPush('{how}'); {V}.resize()")
                        time.sleep(0.12)
                        s.wait(f"{V}.ready && $$('#several .cell .spin').every(x => x.hidden)", 60)          # (a busy computer needs longer for them)
                        assert s.js(OVER) == [[], [], 0], (size, lang, how, large)
                        assert s.js(f"{ABOUT}; {OVER}") == [[], [], 0], (size, lang, how, large, 'estimated')            # the sizes are estimated at first, and longer by that
                        assert s.js(f"{V}.list.length") == n and s.js(f"{V}.w") >= least, (size, large, s.js(f"[{V}.list.length, {V}.w]"))
                s.js("Compare.setPush('')")
                time.sleep(0.05)
        s.resize(1440, 900, 1.5)
        time.sleep(0.4)
        assert s.js("(() => { const r = $('#gl2').getBoundingClientRect(), k = devicePixelRatio, whole = x => Math.abs(x * k - Math.round(x * k)) < 0.02; return [k, $('#gl2').width / r.width, whole(r.left), whole(r.top)]; })()") == [1.5, 1.5, True, True]
    finally:
        s.resize(1440, 900)
        s.js("document.documentElement.classList.remove('large'); language('en'); Compare.setPush('')")


def test_the_sizes_fit_beside_the_wheel_too(page):
    """While a picture is being made. (The wheel stood in the line of the name once, and test_it_fits_everywhere
    went red by it, now and then, on a busy computer.)"""
    s, cut, wheels = page, [], []
    opened(s, "night.tif", "e4")
    grid(s)
    making = (f"(() => {{ const v = {V}, was = [...v.done]; v.done = was.map(() => false); Several.caps(); {ABOUT}; const o = {OVER}, "
              "n = $$('#several .cell .spin').filter(x => !x.hidden).length; v.done = was; return [n, o[1]]; })()")
    try:
        for large, size, lang, how in (("false", (960, 700), "en", "s"), ("true", (860, 640), "pt", "s"), ("true", (1440, 900), "en", "e6s"), ("true", (1440, 900), "pt", "e6s")):
            s.js(f"document.documentElement.classList.toggle('large', {large})")
            s.resize(*size)
            s.js(f"language('{lang}'); Compare.setPush('{how}'); {V}.resize()")
            s.wait(f"{V}.ready", 60)
            n, out = s.js(making)
            wheels.append(n)
            cut += out
    finally:
        s.resize(1440, 900)
        s.js("document.documentElement.classList.remove('large'); language('en'); Compare.setPush(''); $$('#several .cell').forEach(c => c.dataset.says = ''); Several.caps()")
    if min(wheels) < 6:
        raise RuntimeError(f"no wheels, so nothing was tried: {wheels}")
    assert not cut


def test_by_the_keys_alone(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    s.js("$('#several .cell:nth-child(6) button').focus()")
    s.cdp("Input.dispatchKeyEvent", type="keyDown", key="Enter", windowsVirtualKeyCode=13, text="\r")
    s.cdp("Input.dispatchKeyEvent", type="keyUp", key="Enter", windowsVirtualKeyCode=13)
    s.wait("Compare.d === 1", 5)
    assert s.js("document.activeElement.closest('.cell')?.dataset.id") == "1"
    s.cdp("Input.dispatchKeyEvent", type="keyDown", key="Tab", windowsVirtualKeyCode=9)
    s.cdp("Input.dispatchKeyEvent", type="keyUp", key="Tab", windowsVirtualKeyCode=9)
    assert s.js("document.activeElement.closest('.cell')?.dataset.id") == "2"
    assert json.dumps(s.js("$$('#several .cell button').map(b => b.getAttribute('aria-label'))")).count("JXL") == 6


@pytest.mark.parametrize("scale", [1, 1.25, 1.5, 2])
def test_each_pixel_of_the_photo_is_a_square_of_the_screen(page, tmp_path, scale):
    """At any scale of Windows: what stands on the screen in each picture is the photo's own pixels, twice as large at 200 %."""
    import numpy as np
    from PIL import Image
    from test_gui_deeper import WIDE

    from gui import imaging as im
    from gui import push
    s = page
    opened(s, "night.tif", "e4")
    grid(s)
    try:
        s.resize(1440, 900, scale)
        s.js(f"$('#nav').hidden = true; $('#nav').style.visibility = 'hidden'; $('#several-note').style.visibility = 'hidden'; {V}.resize(); {V}.fitting = false; {V}.fly(610, 505, 2, 0)")
        time.sleep(0.4)
        s.wait(f"{V}.ready", 60)
        s.shot(tmp_path / "a.png")
        got = np.asarray(Image.open(tmp_path / "a.png").convert("RGB"))
        left, top, k = s.js("(() => { const r = $('#gl2').getBoundingClientRect(); return [r.left * devicePixelRatio, r.top * devicePixelRatio, devicePixelRatio]; })()")
        assert k == scale
        ox, oy = s.js(f"{V}.origin()")
        w, h = s.js(f"[{V}.w, {V}.h]")
        for i, how in ((0, ""), (1, "e4")):
            whole = im.to8(im.to_srgb16(push.pushed(im.Pixels(night(), WIDE), how)))
            want = np.repeat(np.repeat(whole, 2, 0), 2, 1)[-oy:-oy + h, -ox:-ox + w]
            a, b = s.js(f"{V}.at({i})")
            x, y = round(left) + a, round(top) + b
            seen = got[y:y + h, x:x + w]
            assert seen.shape == want.shape and np.array_equal(seen[6:-6, 6:-6], want[6:-6, 6:-6]), (scale, i, int((seen != want).any(-1).sum()))
    finally:
        s.js("$('#nav').style.visibility = $('#several-note').style.visibility = ''")
        s.resize(1440, 900)


# --- which ones, one at a time, and without the names

first = lambda s: s.js("App.state.settings.several = {}; Several.joined = []; Several.renew()")
keys = lambda s: [x[0].split()[-1] for x in names(s)]
enter = lambda s, k, code: (s.cdp("Input.dispatchKeyEvent", type="keyDown", key=k, windowsVirtualKeyCode=code, **({"text": "\r"} if k == "Enter" else {})), s.cdp("Input.dispatchKeyEvent", type="keyUp", key=k, windowsVirtualKeyCode=code))


def test_change_add_and_take_out(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    first(s)
    s.click("#several .cell:nth-child(5) button")                          # 0.5
    s.wait("!$('#several-menu').hidden", 5)
    assert s.js("$('#several-menu h2').textContent") == "Instead of JXL 0.5"
    assert {"0.05", "0.1", "0.3", "0.5", "1", "2", "JPEG 100"} == set(s.js("$$('#several-menu .picks :disabled').map(b => b.textContent)"))      # none twice
    s.js("$$('#several-menu .picks button').find(b => b.textContent === '0.7').click()")
    s.wait("$('#several-menu').hidden", 5)
    assert keys(s) == ["Original", "0.05", "0.1", "0.3", "0.7", "1", "2", "100"]
    s.click("#several-bar [data-line=another]")
    s.wait("!$('#several-menu').hidden", 5)
    s.js("$('#several-menu input').value = '3,456'; $('#several-menu .typed button').click()")
    assert keys(s) == ["Original", "0.05", "0.1", "0.3", "0.7", "1", "2", "3.46", "100"]
    s.js("$('#several .cell:nth-child(8) button').focus()")
    enter(s, "Delete", 46)
    assert "3.46" not in keys(s) and s.js("!!document.activeElement.closest('.cell')")
    s.js("$('#several .cell:nth-child(8) button').focus()")
    enter(s, "ArrowDown", 40)
    s.wait("!$('#several-menu').hidden", 5)
    s.js("$$('#several-menu .picks button').find(b => b.textContent === 'JPEG 95').click()")
    s.js("Several.put('j90')")
    assert keys(s)[-2:] == ["95", "90"]
    s.wait(f"{V}.ready", 60)
    for d in (0.06, 0.2, 0.5, 5):
        s.js(f"Several.put({d})")
    assert len(keys(s)) == 13
    s.click("#several-bar [data-line=another]")
    assert "12 already" in s.js("$('#several-menu').innerText") and not s.js("$('#several-menu .picks')")
    enter(s, "Escape", 27)
    assert s.js("$('#several-menu').hidden && Several.on")
    s.js("Compare.choose(0.75)")                                           # with twelve, the chosen one stands in for the nearest
    assert len(keys(s)) == 13 and "0.75" in keys(s) and "0.7" not in keys(s)
    s.js("Compare.choose(0.7)")
    s.wait("fetch('/api/state', { headers: { 'X-Token': TOKEN } }).then(r => r.json()).then(r => r.settings.several.master?.length === 12)", 10)
    assert s.js("App.state.settings.several.master") == [0.05, 0.06, 0.1, 0.2, 0.3, 0.5, 0.7, 1, 2, 5, "j95", "j90"]
    s.js("Several.keep([0.1, 1]); Compare.choose(0.1); Several.joined = []; Several.renew()")
    s.js("Several.out(0.1)")                                               # the chosen one goes: the nearest is chosen
    assert keys(s) == ["Original", "1"] and s.js("Compare.d") == 1
    s.js("Several.out(1)")                                                 # one always stays beside the original
    assert keys(s) == ["Original", "1"]
    s.click("#several .cell:nth-child(2) button")
    s.js("$$('#several-menu .link').at(-1).click()")
    assert keys(s)[1:] == ["0.05", "0.1", "0.3", "0.5", "1", "2", "100"]
    s.js("Compare.choose(0.1)")


def test_one_at_a_time(page):
    s = page
    opened(s, "night.tif", "e")
    grid(s)
    first(s)
    s.wait(f"{V}.ready", 60)
    s.js(f"{V}.pan(9999, 9999)")                                            # the corner of the photo
    many, before = s.js(f"{V}.w"), s.js(f"[{V}.x, {V}.y]")
    s.key("l")
    s.wait(f"{V}.solo >= 0 && {V}.ready", 60)
    at = lambda: s.js("$$('#several .cell').filter(c => !c.hidden).map(c => $('b', c).textContent + $('em', c).textContent)")
    assert at() == ["JXL 0.1+2 stops"] and s.js(f"{V}.w") > 2.5 * many      # the chosen one first
    seen, where = [], s.js(f"[{V}.x, {V}.y, {V}.scale]")
    for _ in range(8):
        enter(s, "ArrowRight", 39)
        seen += at()
        assert s.js(f"{V}.ready")                                          # the next one is there at once
    assert seen == ["JXL 0.3+2 stops", "JXL 0.5+2 stops", "JXL 1+2 stops", "JXL 2+2 stops", "JPEG 100+2 stops", "Original+2 stops", "JXL 0.05+2 stops", "JXL 0.1+2 stops"]
    assert s.js(f"[{V}.x, {V}.y, {V}.scale]") == where
    s.key(" ", up=False)
    assert at() == ["Original+2 stops"]
    s.key(" ", down=False)
    s.js("Several.play()")
    s.wait("$('.cell:not([hidden]) b').textContent === 'JXL 0.5'", 6)
    s.key("l")
    assert s.js(f"{V}.solo < 0 && !Several.playing && {V}.w") == many and s.js(f"[{V}.x, {V}.y]") == before
    x, y = pane(s, 5)
    for n in (1, 2):
        s.mouse("mousePressed", x, y, button="left", clickCount=n, buttons=1)
        s.mouse("mouseReleased", x, y, button="left", clickCount=n)
    s.wait(f"{V}.solo === 5", 5)
    enter(s, "Escape", 27)
    s.wait(f"{V}.solo < 0", 5)
    s.js("Compare.choose(0.1)")


def words_of(s):
    """All the page says of the pictures, also to somebody who does not see them, and what a look into the page would tell."""
    return s.js("$('#several').outerHTML + ($('#tip').hidden ? '' : $('#tip').outerHTML)")


def test_the_round_without_names(page):
    s = page
    opened(s, "night.tif", "e4", verdict=True)
    grid(s)
    first(s)
    s.wait(f"{V}.ready", 60)
    s.js("$('#several-bar').style.height = '70px'")                          # (the same room below them in the round and after it)
    s.key("b")
    s.wait(f"Several.round && {V}.ready && !{V}.veiled", 60)
    s.move(5, 5)
    html = words_of(s)
    assert not [w for w in ("JXL", "JPEG", "jxl", "0.05", "0.1", "0.3", "0.5", "MB", "KB", "j100", "aria-haspopup") if w in html], html
    assert [x[0] for x in names(s)] == ["Original", *"12345678"] and len({x[1] for x in names(s)}) == 1
    colours = s.js("[...new Set($$('#several .cell button').map(b => getComputedStyle(b).color + getComputedStyle(b).backgroundColor + b.className))]")
    assert len(colours) == 1
    truth = s.js("Several.round.list.map(q => [q.key, !!q.twin])")
    assert truth[0] == ["o", False] and sorted(k for k, _ in truth[1:]) == sorted(["o", "0.05", "0.1", "0.3", "0.5", "1", "2", "j100"]) and sum(t for _, t in truth) == 1
    s.key(" ", up=False)                                                   # no original by a press: it would tell which one is the twin
    assert not s.js(f"{V}.list.some((_, i) => {V}.orig(i))")
    s.key(" ", down=False)
    for k in "p[]lvhg":                                                    # nor another push, distance or view
        s.key(k)
    assert s.js("Several.round && Compare.push === 'e4' && Compare.d === 0.1 && Several.on")
    # Clicked away: those at 1 and 2. One of them by the keys, and one that was a slip of the hand.
    where = {k: i for i, (k, t) in enumerate(truth) if not t and i}
    for k in ("1", "0.05", "0.05"):
        x, y = pane(s, where[k])
        s.down(x, y)
        s.up(x, y)
        time.sleep(0.1)
    s.js(f"$('#several .cell:nth-child({where['2'] + 1}) button').focus()")
    enter(s, "Enter", 13)
    assert s.js("[...Several.round.out].sort()") == sorted([where["1"], where["2"]])
    assert not [w for w in ("JXL", "JPEG", "jxl") if w in words_of(s)]
    s.js("$('#several-bar .primary').click()")
    assert s.js("$('#several-bar p').textContent") == "You took out 1 and 2. These you could not tell from the original here: 0.05, 0.1, 0.3, 0.5, and JPEG 100."
    told = [x[0] for x in names(s)]
    assert told == ["Original" if k == "o" else "JPEG 100" if k == "j100" else "JXL " + k for k, _ in truth]
    # And each name stands over its own picture.
    s.wait(f"{V}.ready", 30)
    after = {n: shown(s, i) for i, n in enumerate(told) if i}
    s.js("Several.end()")
    s.wait(f"!Several.round && {V}.ready", 60)
    time.sleep(0.5)
    s.wait(f"{V}.ready", 60)
    plain = {n: shown(s, i) for i, n in enumerate(x[0] for x in names(s)) if i}
    s.js("$('#several-bar').style.height = ''")
    assert after == plain and s.js("$('#bar').inert || $('#cmp-panel').inert") is False


def test_what_the_round_says(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    first(s)
    s.wait(f"{V}.ready", 60)

    def says(*gone, lang="en"):
        s.js(f"language('{lang}'); Several.nameless()")
        s.wait(f"Several.round && !{V}.veiled", 60)
        s.js(f"for (const q of Several.round.list.slice(1)) if ({json.dumps(gone)}.includes(q.twin ? 'twin' : q.key)) Several.away(q); Several.tell()")
        a = s.js("Several.verdict()")
        s.js("Several.end(); language('en')")
        return a
    assert says() == "You took none out: here you could not tell any of them from the original."
    assert says("twin", "2").startswith("You took out 2. These") and says("twin", "2").endswith("so here the difference doesn't tell which is better.")
    assert "Você tirou 1 e 2. Estas você não distinguiu do original aqui: 0,05, 0,1, 0,3, 0,5 e JPEG 100." == says("1", "2", lang="pt")
    assert says("0.05", "0.1", "0.3", "0.5", "1", "2", "j100") == "You took out 0.05, 0.1, 0.3, 0.5, 1, 2, and JPEG 100."
    for how in ("Compare.other(1)", "go('photos')", "Compare.mode('hold')"):      # wherever somebody goes, the round is over
        s.js("Several.nameless()")
        s.wait("Several.round", 60)
        s.js(how)
        assert not s.js("Several.round") and not s.js("$('#compare').classList.contains('testing')")
        opened(s, "night.tif")
        grid(s)


def test_the_new_line_and_its_box_fit(page):
    s = page
    opened(s, "night.tif", "e4")
    grid(s)
    first(s)
    over = "(() => { const b = $('#several-bar').getBoundingClientRect(); return $$('#several-bar > *').filter(x => x.offsetParent && x.textContent && x.nodeName !== 'P' && (x.getBoundingClientRect().right > b.right + 1 || x.scrollWidth > x.clientWidth + 1)).map(x => x.textContent); })()"
    try:
        for size in ((860, 640), (1440, 900)):
            for large in ("false", "true"):
                for lang in ("en", "pt", "ja"):
                    s.resize(*size)
                    s.js(f"document.documentElement.classList.toggle('large', {large}); language('{lang}')")
                    time.sleep(0.1)
                    assert s.js(over) == [], (size, lang)
                    s.js("Several.enlarge()")
                    assert s.js(over) == [], (size, lang)
                    s.js("Several.enlarge(); Several.nameless()")
                    s.wait(f"Several.round?.seen && !{V}.veiled", 60)
                    assert s.js(over) == [] and s.js("$('#several-bar').getBoundingClientRect().height") < 125, (size, lang)
                    s.js("Several.away(Several.round.list[1]); Several.tell()")
                    assert s.js(over) == [] and s.js("$('#several-bar').scrollHeight <= $('#several-bar').clientHeight + 1"), (size, lang)
                    s.js("Several.end(); $('#several .cell:last-child button').click()")
                    box = s.js("(() => { const m = $('#several-menu').getBoundingClientRect(), a = $('#several').getBoundingClientRect(); return [m.width > 100, m.left >= a.left, m.right <= a.right, m.top >= a.top, m.bottom <= a.bottom]; })()")
                    assert all(box), (size, lang, box)
                    s.js("Several.menu()")
    finally:
        s.js("document.documentElement.classList.remove('large'); language('en')")
        s.resize(1440, 900)


def test_saving_asks_for_what_is_on_the_screen(page):
    """Windows' own dialog is not opened here: what the page asks for is caught, and answered."""
    s = page
    opened(s, "night.tif", "e4")
    grid(s)
    first(s)
    s.js("window.sent = []; window.answer = { name: 'Comparison 2026-12-29.png', photos: true }; const real = post; window.undo = () => { post = real; }; post = async (p, b) => p === 'several_save' ? (sent.push(b), answer) : real(p, b); void 0")
    try:
        s.js(f"{V}.zoomTo(1.7, undefined, undefined, 0)")
        s.wait(f"{V}.ready", 60)
        s.cdp("Input.dispatchKeyEvent", type="keyDown", key="s", windowsVirtualKeyCode=83, modifiers=2)
        s.cdp("Input.dispatchKeyEvent", type="keyUp", key="s", windowsVirtualKeyCode=83, modifiers=2)
        s.wait("!$('#several-menu').hidden", 5)
        assert "It is saved at 200%." in s.js("$('#several-menu').innerText") and s.js("document.activeElement.textContent") == "Save as ..."
        s.js("$('#several-menu .check input').click(); $('#several-menu .primary').click()")
        s.wait("sent.length === 1", 5)
        b = s.js("sent[0]")
        assert b["scale"] == 2 and s.js(f"{V}.scale") == 2 and b["small"] is False and [b["x"], b["y"]] == s.js(f"[{V}.x, {V}.y]")
        assert b["items"] == [["o", ""], ["o", "e4"], ["0.05", "e4"], ["0.1", "e4"], ["0.3", "e4"], ["0.5", "e4"], ["1", "e4"], ["2", "e4"], ["j100", "e4"]]
        assert b["says"][0][:2] == ["Original", "as it is"] and b["says"][3][:2] == ["JXL 0.1", "+4 stops"] and b["says"][8][2].endswith("8 bits")
        assert b["head"][:2] == ["Cut-out at 200%", "All but the first brightened: +4 stops"] and "{libjxl}" in b["head"][3] and "night" not in json.dumps(b)
        s.wait("$('#several-bar .saved')", 5)
        assert s.js("$('#several-bar .saved').innerText") == "Saved: Comparison 2026-12-29.png Show it in its folder There are photos in that folder: it counts as one of them there."
        s.js("answer = { cancelled: true }; Several.save(2)")
        s.wait("sent.length === 2 && !Several.saving", 5)
        assert not s.js("$('#several-bar .saved')") and s.js("$('#toast').hidden")
        s.js("Several.nameless()")
        s.wait("Several.round", 60)
        assert not s.js("$('#several-bar [data-line=save]')")              # its names would be the answer
        s.js("Several.end()")
    finally:
        s.js("undo()")


# --- after the check of 29 December

def test_the_round_waits_for_all_and_says_what_is_missing(page):
    """It never begins with an empty place, never stands still without a word, and gives no verdict of what nobody saw."""
    s = page
    opened(s, "night.tif")
    grid(s)
    first(s)
    s.js(f"{V}.fitting = false; {V}.fly(300, 300, 2, 0)")
    s.wait(f"{V}.ready", 60)
    s.js(f"{V}.fly(1200, 900, 2, 0); Several.nameless()")                 # nothing of that place is there yet
    assert not s.js("Several.round") and "begins when all" in s.js("$('#several-note').innerText")
    s.wait("Several.round", 60)
    assert s.js(f"{V}.ready")
    s.js("Several.end()")
    s.wait(f"{V}.ready", 60)
    s.js(f"{V}.fly(300, 900, 2, 0); Several.nameless()")
    enter(s, "Escape", 27)                                                 # thought better of it
    s.wait(f"{V}.ready", 60)
    time.sleep(0.3)
    assert not s.js("Several.round")
    # One that could not be made: said at once, by its name.
    s.js("window.ask = post; post = async (p, b) => { const a = await ask(p, b); if (p === 'several_tiles' && b.key === '2') new Uint8Array(a).fill(0, 0, b.tiles.length); return a; }; for (const k of [...Several.v.tiles.keys()]) if (k.startsWith('2|')) Several.v.tiles.delete(k); Several.v.draw(); void 0")
    try:
        s.wait(f"{V}.done.filter(x => !x).length === 1", 10)
        s.js("Several.heard({ id: Compare.photo.id, key: '2', e: Compare.e, kind: 0, error: 'made up' }); Several.nameless()")
        s.wait("!$('#toast').hidden", 5)
        assert not s.js("Several.round") and s.js("$('#toast p').textContent") == "For this all of the pictures must be there. This one is not: JXL 2."
        s.js("post = ask; Several.failed.clear(); $('#toast').hidden = true; for (const k of [...Several.v.tiles.keys()]) if (k.startsWith('2|')) Several.v.tiles.delete(k); Several.v.draw(); void 0")
        s.wait(f"{V}.ready", 60)
        # And one that fails at the next place, in the middle of a round: it is over, and nothing is concluded.
        s.key("b")
        s.wait(f"Several.round && !{V}.veiled", 60)
        s.js("post = async (p, b) => { const a = await ask(p, b); if (p === 'several_tiles' && b.key === '2') new Uint8Array(a).fill(0, 0, b.tiles.length); return a; }; void 0")
        s.js(f"{V}.pan(-700, -300)")
        s.wait(f"{V}.veiled", 5)
        assert s.js("$('#several-bar .primary').disabled")
        s.js("Several.tell()")
        assert not s.js("Several.round.told") and "You took" not in s.js("$('#several-bar').innerText")
        s.js("Several.heard({ id: Compare.photo.id, key: '2', e: Compare.e, kind: 0, error: 'made up' })")
        s.wait("!Several.round", 10)
        assert "could not be made here, so the round is over" in s.js("$('#toast p').textContent")
    finally:
        s.js("post = ask; Several.failed.clear(); $('#toast').hidden = true; void 0")


def test_not_one_frame_gives_the_original_away(page):
    """At a place that was left before all were made and is visited again in the round, some are there and some are not."""
    s = page
    opened(s, "night.tif")
    grid(s)
    first(s)
    s.js(f"{V}.fitting = false; {V}.fly(900, 700, 2, 0)")
    s.wait(f"{V}.ready", 60)
    s.js(f"window.drawn = []; const draws = {V}.gl.drawArrays.bind({V}.gl); {V}.gl.drawArrays = (...a) => {{ const v = {V}; if (v.quietly) {{ const l = v.level(), c = v._cells(l); drawn.push(v.list.every(q => c.every(([x, y]) => v._find(q.which, v.whole, l, x, y)?.[2]))); }} draws(...a); }}; void 0")
    s.key("b")
    s.wait(f"Several.round && !{V}.veiled", 60)
    for _ in range(4):
        s.js(f"{V}.pan(-520, 0)")
        time.sleep(0.12)                                                   # the originals are there first
        s.js(f"{V}.pan(520, 0)")
        s.wait(f"!{V}.veiled", 60)
        s.js(f"{V}.pan(-520, 0)")
        s.wait(f"!{V}.veiled", 60)
        s.js(f"{V}.pan(520, 0); for (const k of [...{V}.tiles.keys()]) if (!k.startsWith('o|') && Math.random() < 0.3) {V}._drop(x => x === k)")
        s.wait(f"!{V}.veiled && {V}.ready", 60)
    assert s.js("drawn.length") > 20 and s.js("drawn.every(Boolean)")
    s.js(f"Several.end(); delete {V}.gl.drawArrays")


def test_the_whole_photo_stays_when_it_is_asked_for(page):
    """Nothing comes flying after somebody has looked elsewhere: neither to the verdict's worst part nor to the hard place it goes to by itself."""
    s = page
    for push in ("", "e4"):
        opened(s, "night.tif", push)
        s.js("Compare.photo.hard = {}; Compare.results.get(Compare.key()).score = null; Compare.results.get(Compare.key()).worst = []")
        s.key("v")
        s.wait("Several.on", 5)
        s.click("#zooms [data-zoom=fit]")
        s.wait("!Compare.hunting", 60)
        s.js("(r => { if (Compare.flyWhenKnown) Compare.toWorst(0, true); })(Compare.take({ ...Compare.r, score: 88, worst: [[400, 400, 88, 'dark']] }))")
        time.sleep(0.7)
        assert s.js(f"{V}.fitting && {V}.x") == 800, push
        s.js("Compare.toHard && 0")
    s.js("Compare.setPush('e4'); $('#worst-go').click()")                  # asked for with the button, it goes there
    s.wait(f"!{V}.fitting", 60)


def test_the_arrows_of_a_slider_are_the_sliders(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    first(s)
    s.key("l")
    s.wait(f"{V}.solo >= 0 && {V}.ready", 60)
    at = s.js("Several.large")
    s.js("$('#cmp-more').open = true")
    for css in ("#d-range", "#effort", "#ladder .on"):
        s.js(f"$('{css}').focus()")
        assert s.js("(() => { const e = new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true, cancelable: true }); document.activeElement.dispatchEvent(e); return Several.large; })()") == at, css
    s.js("$('#gl2').focus()")
    enter(s, "ArrowRight", 39)
    assert s.js("Several.large") != at
    s.key("l")
    s.js("Compare.choose(0.1)")


def test_no_memory_for_one_is_said_in_its_place(page):
    s = page
    opened(s, "night.tif")
    grid(s)
    first(s)
    s.wait(f"{V}.ready", 60)
    s.js(f"Object.defineProperty({V}, 'whole', {{ get: () => true, configurable: true }}); window.ask = post; post = async (p, b) => p === 'several_tiles' && b.key === '0.5' ? new Uint8Array(b.tiles.length).buffer : ask(p, b); {V}.draw(); void 0")
    of = "$$('#several .cell').find(c => $('b', c).textContent === 'JXL 0.5')"
    try:
        s.wait(f"{V}.done[{V}.list.findIndex(q => q.key === '0.5')] === false", 30)
        time.sleep(0.5)
        s.js("Several.heard({ id: Compare.photo.id, key: '0.5', e: Compare.e, kind: 0, short: true })")
        assert "Too little free memory" in s.js(f"$('p', {of}).textContent") and s.js(f"$('.spin', {of}).hidden") and s.js("Several.missing().some(q => q.key === '0.5')")
        s.js("post = ask; Several.heard({ id: Compare.photo.id, key: '0.5', e: Compare.e, kind: 2 })")
        assert s.js("!Several.short.size")
    finally:
        s.js(f"post = ask; delete {V}.whole; Several.short.clear(); {V}.draw(); void 0")
