"""The photos of the first screen: rows that fill the width with nothing cut,
the size, that nothing jumps, and pictures large enough for the size they are
shown in. And the Settings page: a sentence for every choice."""
import io
import itertools
import json
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import imaging as im, library, paths, server  # noqa: E402
from gui.dev import drive  # noqa: E402
from gui.shell import EdgeShell  # noqa: E402

browser = pytest.mark.skipif(not EdgeShell.find_browser(), reason="needs a browser")


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    from PIL import Image
    d = tmp_path_factory.mktemp("grid")
    r = np.random.default_rng(1)
    for n in range(2):
        Image.fromarray(r.integers(90, 160, (480, 640, 3), np.uint8)).save(d / f"{n}.jpg", quality=70)
    with drive.Session([d], data=d / "data", size=(1440, 900)) as s:
        s.js("language('en'); App.state.settings.hinted = true")
        s.wait("App.photos?.done")
        # Made-up photos have no pictures: nobody asks for them here.
        s.js("window.real = {load: Grid.load, sharpen: Grid.sharpen}; Grid.load = () => {}; Grid.sharpen = () => {}")
        s.js("""window.made = (sizes, folders = 1, facts = true, id = 'm' + Math.random(), kind = i => 'tiff') => {
            const items = sizes.map(([w, h], i) => ({ id: id + '-' + i, name: 'photo ' + i + '.tif', folder: folders > 1 ? 'f' + Math.floor(i * folders / sizes.length) : '', kind: kind(i), size: 5e7, w: facts ? w : 0, h: facts ? h : 0, bits: 16, ok: true, treat: '', unread: false }));
            const kinds = {}; for (const i of items) (kinds[i.kind] ??= { n: 0, size: 0, scan: 0, eight: 0, jpeg: 0, bad: 0 }).n++;
            App.kindsTouched = facts;
            Photos.set({ id, label: 'x', root: 'x', is_folder: true, kinds, other: 0, unread: 0, folders, scanned: true, done: facts, capped: false, items }); return id; }""")
        s.js("window.at = id => { const c = Grid.cells.get(id).getBoundingClientRect(), b = $('#grid').getBoundingClientRect(); return [c.top - b.top, c.left - b.left, c.width, c.height]; }")
        s.js("window.settled = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(r))))")
        yield s
        assert not [x for x in s.log if "/api/thumb" not in x], s.log


def mixed(n, seed=1):
    r = np.random.default_rng(seed)
    shapes = [(6000, 4000)] * 5 + [(4000, 6000)] * 3 + [(5000, 5000), (12000, 3000), (30000, 2000), (900, 9000), (4000, 3000)]
    return [list(shapes[i]) for i in r.integers(0, len(shapes), n)]


# --- the rows, as numbers --------------------------------------------------------------------

@browser
def test_rows_fill_the_width_and_nothing_is_cut(page):
    seen = 0
    for seed in range(40):
        n = 1 + seed * 7 % 60
        shapes = [min(12, max(1 / 12, w / h)) for w, h in mixed(n, seed)]
        for width, h in ((700, 160), (1300, 230), (2400, 700)):
            rows = page.js(f"Grid.rows({shapes}, {width}, {h})")
            assert [r["from"] for r in rows] + [n] == [0] + [r["to"] for r in rows]         # each photo once, in order
            for r in rows:
                wide = sum(max(84, s * r["h"]) for s in shapes[r["from"]:r["to"]]) + 14 * (r["to"] - r["from"] - 1)
                assert wide <= width + 0.01
                if r["to"] < n and r["h"] < h * 1.4 - 0.01:
                    assert wide > width - 0.01                                               # filled
                    seen += 1
                assert r["h"] <= h * 1.4 + 0.01
            assert rows[-1]["h"] <= h * 1.25 + 0.01 or len(rows) == 1 or rows[-1]["to"] - rows[-1]["from"] == 1 and rows[-1]["h"] <= h * 1.4 + 0.01
    assert seen > 200


@browser
@pytest.mark.parametrize("size", [(1440, 900), (1000, 640), (2500, 1350)])
def test_a_few_photos_use_the_page_and_many_scroll(page, size):
    page.resize(*size)
    page.js("App.state.settings.grid = 0; go('photos')")
    for sizes in ([[6000, 4000]], [[4000, 6000]], [[6000, 4000]] * 5, [[6000, 4000], [4000, 6000], [5000, 5000]] * (4 if size[0] > 1000 else 2), [[30000, 2000]], [[900, 9000]]):
        page.js(f"made({json.dumps(sizes)}); settled()")
        assert page.js("$('#grid').scrollHeight <= $('#grid').clientHeight"), sizes[:2]
        if [30000, 2000] not in sizes and [900, 9000] not in sizes:
            low, wide = page.js("(()=>{const b = $('#grid'), r = [...Grid.cells.values()].map(c => c.getBoundingClientRect()), q = b.getBoundingClientRect(); return [(Math.max(...r.map(x => x.bottom)) - q.top) / b.clientHeight, (Math.max(...r.map(x => x.right)) - q.left) / b.clientWidth]})()")
            assert low > 0.72 or wide > 0.95, (sizes[:2], low, wide)
    page.js(f"made({json.dumps(mixed(200))}); settled()")
    assert 120 <= page.js("Grid.h") <= 230 and page.js("$('#grid').scrollHeight > 2 * $('#grid').clientHeight")
    assert page.js("$('#grid').scrollWidth <= $('#grid').clientWidth")
    # a small picture is not blown up to fill a page
    page.js("made([[300, 200]]); settled()")
    assert page.js("$('.cell .pic').offsetHeight") <= 201
    page.resize(1440, 900)


@browser
def test_every_photo_keeps_its_shape_on_the_page(page):
    page.js(f"App.state.settings.grid = 0; made({json.dumps(mixed(80, 5))}, 3); settled()")
    got = page.js("Grid.spots.map(s => { const i = App.photos.items.find(x => x.id === s.id), p = $('.pic', s.c).getBoundingClientRect(); return [i.w / i.h, p.width, p.height, s.c.classList.contains('narrow')]; })")
    assert len(got) == 80 and any(x[3] for x in got)
    for shape, w, h, narrow in got:
        shape = min(12, max(1 / 12, shape))
        assert w >= 83 and (narrow and shape * h < 84 or abs(w - shape * h) <= 1 + shape), (shape, w, h)
    # none lies over another
    rects = page.js("[...Grid.cells.keys()].map(at)")
    for a, b in zip(rects, rects[1:]):
        assert b[0] >= a[0] + a[3] - 0.5 or (abs(a[0] - b[0]) < 0.1 and b[1] >= a[1] + a[2] + 12)


# --- nothing jumps ---------------------------------------------------------------------------------

def first(page):
    """The first photo that can be seen, and where."""
    return page.js("(()=>{for (const id of Grid.cells.keys()) { const r = at(id); if (r[0] + r[3] > 0) return [id, r[0]]; }})()")


@browser
def test_what_one_looks_at_stays_when_the_window_changes(page):
    page.js(f"App.state.settings.grid = 0; made({json.dumps(mixed(900))}, 9); settled()")
    for top in (4000, 20000):
        page.js(f"$('#grid').scrollTop = {top}; settled()")
        id_, y = first(page)
        part = y / page.js(f"at('{id_}')[3]")
        for size in ((1100, 700), (1900, 1000), (700, 900), (1440, 900)):
            page.resize(*size)
            page.js("settled()")
            time.sleep(0.15)
            now = page.js(f"at('{id_}')")
            assert abs(now[0] / now[3] - part) < 0.02 or part > 0 and abs(now[0] - y) < 2, (top, size)      # as much of it is above the edge
        assert abs(now[0] - y) < 2
        page.js("language('pt'); settled()")                       # made anew
        assert abs(page.js(f"at('{id_}')[0]") - y) < 2
        page.js("go('settings'); go('photos'); settled()")
        assert abs(page.js(f"at('{id_}')[0]") - y) < 2
        page.js("language('en'); settled()")


@browser
def test_it_stays_too_when_the_shapes_come_in_later(page):
    sizes = json.dumps(mixed(1500, 8))
    id_ = page.js(f"App.state.settings.grid = 0; made({sizes}, 1, false)")
    page.js("$('#grid').scrollTop = 9000; settled()")
    f, y = first(page)
    page.js(f"made({sizes}, 1, true, '{id_}'); settled()")
    assert f != id_ + "-0" and abs(page.js(f"at('{f}')[0]") - y) < 2
    page.js(f"made({sizes}, 1, true, '{id_}'); settled()")              # the same news again
    assert abs(page.js(f"at('{f}')[0]") - y) < 2
    # and when one kind of file is left out
    page.js(f"window.mix = made({sizes}, 1, true, 'mix', i => i % 3 ? 'tiff' : 'jpeg'); $('#grid').scrollTop = 9000; settled()")
    page.js("App.kinds.delete('jpeg'); settled()")
    keep = next(i for i in page.js("Grid.spots.filter(s => s.y + s.h > $('#grid').scrollTop).map(s => s.id)") if int(i.split("-")[1]) % 3)
    f, y = first(page)
    page.js("Photos.render(); settled()")
    if f == keep:
        assert abs(page.js(f"at('{f}')[0]") - y) < 2
    assert page.js("Grid.cells.size") == 1000


@browser
def test_the_size_is_chosen_and_kept(page):
    page.js(f"App.state.settings.grid = 0; made({json.dumps([[6000, 4000]] * 400)}); $('#grid').scrollTop = 5000; settled()")
    assert page.js("$('#grid-fill').getAttribute('aria-pressed')") == "true"
    id_, X, Y = page.js("(()=>{const e = $$('.cell').find(c => c.getBoundingClientRect().top > 350), r = e.getBoundingClientRect(); return [e.dataset.id, r.x + 20, r.y + 90]})()")
    part = lambda: page.js(f"(()=>{{const r = Grid.cells.get('{id_}').getBoundingClientRect(); return ({Y} - r.top) / r.height}})()")
    was, h = part(), page.js("Grid.h")
    for dy in (-120, -120, -120, 120, 120, 120, 120, 120):                 # Ctrl and the wheel, over that photo
        page.cdp("Input.dispatchMouseEvent", type="mouseWheel", x=X, y=Y, deltaX=0, deltaY=dy, modifiers=2)
        page.js("settled()")
        assert abs(part() - was) < 0.05
    assert page.js("Grid.h") < h * 0.9 and page.js("devicePixelRatio") == 1
    page.js("document.activeElement.blur()")
    for key, code, more in (("+", 187, True), ("-", 189, False), ("0", 48, None)):
        before = page.js("Grid.h")
        page.cdp("Input.dispatchKeyEvent", type="keyDown", key=key, windowsVirtualKeyCode=code, modifiers=2)
        now = page.js("[Grid.h, App.state.settings.grid]")
        assert (now[1] == 0) if more is None else (now[0] > before) is more
    page.js("$('#grid-size').value = 60; $('#grid-size').dispatchEvent(new Event('input'))")
    chosen = page.js("App.state.settings.grid")
    assert abs(chosen - 80 * 15 ** 0.6) < 1 and page.js("$('#grid-fill').classList.contains('on')") is False
    page.wait(f"fetch('/api/state', {{headers: {{'X-Token': TOKEN}}}}).then(r => r.json()).then(s => s.settings.grid === {chosen})", 10)
    page.js("$('#grid-fill').click()")
    assert page.js("[App.state.settings.grid, Grid.h]") == [0, h]


@browser
def test_the_keyboard(page):
    page.js("App.state.settings.grid = 200; made(Array.from({length: 300}, () => [6000, 4000])); settled()")
    assert page.js("$$('.cell').filter(c => c.tabIndex === 0).length") == 1
    page.js("$('.cell').focus()")
    now = lambda: page.js("[...Grid.cells.keys()].indexOf(document.activeElement.dataset.id)")
    row = page.js("Grid.spots.filter(s => s.y === Grid.spots[0].y).length")

    def key(k):
        page.key(k)
        r = page.js("(()=>{const r = at(document.activeElement.dataset.id); return [r[0], r[0] + r[3], $('#grid').clientHeight]})()")
        assert r[0] >= -1 and r[1] <= r[2] + 1, k                             # it can be seen
        return now()
    assert row > 2 and key("ArrowRight") == 1 and key("ArrowDown") == 1 + row and key("ArrowDown") == 1 + 2 * row
    assert key("ArrowUp") == 1 + row and key("ArrowLeft") == row and key("End") == 299 and key("ArrowRight") == 299
    assert key("ArrowDown") == 299 and page.js("$$('.cell').filter(c => c.tabIndex === 0).length") == 1
    y = page.js("at(document.activeElement.dataset.id)[0]")                       # the photo with the keyboard on it stays, too
    page.js("Grid.size(140); settled()")
    assert abs(page.js("at(document.activeElement.dataset.id)[0]") - y) < 2 or page.js("$('#grid').scrollTop + $('#grid').clientHeight >= $('#grid').scrollHeight - 2")
    assert key("Home") == 0 and page.js("$('#grid').scrollTop") <= 18
    page.js("App.state.settings.grid = 0")


@browser
def test_five_thousand_photos(page):
    page.js(f"window.many = {json.dumps(mixed(5000))}; made(many, 40); settled()")
    ms = page.js("(()=>{const t = performance.now(); for (const h of [150, 300, 200]) { App.state.settings.grid = h; Grid.layout(); $('#grid').scrollHeight; } App.state.settings.grid = 0; return (performance.now() - t) / 3})()")
    assert page.js("Grid.cells.size") == 5000 and ms < 1500, ms             # (here about 60)
    print(f"{ms:.0f} ms for a layout of 5,000")


@browser
def test_the_names_can_be_read_on_every_grey(page):
    page.js("made([[6000, 4000], [4000, 6000]]); settled()")
    light = lambda css: sum(f * (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4) for f, v in zip((0.2126, 0.7152, 0.0722), [int(x) / 255 for x in re.findall(r"\d+", css)[:3]]))
    for theme in ("dark", "light"):
        for around in ("dark", "mid", "light"):
            page.js(f"App.state.settings.around = '{around}'; theme('{theme}')")
            back, *texts = page.js("[getComputedStyle($('#grid')).backgroundColor, ...$$('.name, .facts, h3', $('#grid')).map(e => getComputedStyle(e).color)]")
            for c in texts:
                a, b = sorted((light(back), light(c)))
                assert (b + 0.05) / (a + 0.05) >= 4.5, (theme, around, c)
    page.js("App.state.settings.around = ''; theme('dark')")


# --- the pictures ---------------------------------------------------------------------------------------

# --- the label with the format ----------------------------------------------------------------------------------------

NAMED = [("a.tif", "tiff"), ("Kyoto_1234.tiff", "tiff"), ("b.jpg", "jpeg"), ("c.JPEG", "jpeg"), ("d.png", "png"), ("e.jxl", "jxl"), ("a rather long name of a photo 写真 0123456789.jxl", "jxl"),
         ("v1.2 final.tif", "tiff"), ("photo.jpg", "tiff")]                       # (the last one: the program says what it is, not the name)


def named(page, w=3000, h=2000, size=200, bad=(), names=NAMED):
    items = [{"id": f"n{n}", "name": x, "folder": "", "kind": k, "size": 5e6, "w": w, "h": h, "bits": 16, "ok": n not in bad, "treat": "", "unread": False} for n, (x, k) in enumerate(names)]
    kinds = {k: {"n": sum(i["kind"] == k for i in items), "size": 1, "scan": 0, "eight": 0, "jpeg": 0, "bad": 0} for k in {i["kind"] for i in items}}
    page.js(f"App.state.settings.grid = {size}; go('photos'); Photos.set({json.dumps({'id': 'named%s' % time.time(), 'label': 'x', 'root': 'x', 'is_folder': True, 'kinds': kinds, 'other': 0, 'unread': 0, 'folders': 1, 'scanned': True, 'done': True, 'capped': False, 'items': items})}); App.kinds = new Set(KINDS); Photos.render()")
    return page.js("""$$('#grid .cell[data-id]').map(c => {
        const r = e => e.getBoundingClientRect(), n = $('.name', c), [stem, end] = n.children, tag = $('.tag', c), pic = r($('.pic', c));
        return { tag: tag.textContent, title: $('.named', c).title, all: stem.textContent + end.textContent, end: end.textContent, endSeen: r(end).top < r(n).bottom - 2, dots: stem.scrollWidth > stem.clientWidth,
                 right: Math.abs(r(tag).right - pic.right), over: r(n).right > r(tag).left - 4, line: Math.abs((r(tag).top + r(tag).bottom) / 2 - (r(n).top + r(n).bottom) / 2), inside: r(tag).bottom <= r(c).bottom, label: c.getAttribute('aria-label') }; })""")


@browser
@pytest.mark.parametrize("size,win,scale", [(80, (1000, 640), 1), (200, (1000, 640), 1), (600, (1440, 900), 1), (1200, (1920, 1040), 1), (80, (500, 320), 2), (200, (960, 520), 2)])
def test_each_photo_says_its_format(page, size, win, scale):
    page.resize(*win, scale)
    try:
        for large in (False, True):
            page.js(f"textSize({str(large).lower()})")
            if page.js("$('#grid').clientWidth - 2 * Grid.EDGE") < 50:              # (no photo has a place there, with a label or without)
                continue
            for w, h in ((3000, 2000), (900, 9000)):                              # the second one is as narrow as they get
                got = named(page, w, h, size)
                assert [g["tag"] for g in got] == ["TIFF", "TIFF", "JPEG", "JPEG", "PNG", "JXL", "JXL", "TIFF", "TIFF"]
                for g, (name, _) in zip(got, NAMED):
                    assert g["title"] == g["all"] == name and g["right"] < 1.5 and not g["over"] and g["line"] < 3 and g["inside"], g
                    assert not (g["dots"] and g["endSeen"]), g                    # the ending goes before the first dot comes
    finally:
        page.js("textSize(false)")
        page.resize(1440, 900)


@browser
def test_the_ending_goes_first_then_the_name_gets_dots(page):
    one = lambda name, size: named(page, 2000, 2000, size, names=[(name, "tiff")] * 30)[0]
    seen = [(g["endSeen"], g["dots"]) for g in (one("ektachrome_sheep.tif", s) for s in range(300, 84, -4))]
    assert seen[0] == (True, False) and seen[-1] == (False, True)
    assert [k for k, _ in itertools.groupby(seen)] == [(True, False), (False, False), (False, True)]
    assert one("a.tif", 90)["endSeen"] and one("no ending", 300)["all"] == "no ending" and one(".tif", 300)["all"] == ".tif"


@browser
def test_the_label_is_read_once(page):
    named(page, bad=(2,))
    tree = page.cdp("Accessibility.getFullAXTree")["nodes"]
    said = [(n["name"]["value"], n.get("description", {}).get("value", "")) for n in tree if n.get("role", {}).get("value") == "button" and n.get("name", {}).get("value", "").startswith(("a.tif", "b.jpg", "photo.jpg"))]
    assert said == [("a.tif, TIFF, 16-bit, 6.0 MP 4.8\u00a0MB", ""), ("b.jpg, JPEG, Can't be used", ""), ("photo.jpg, TIFF, 16-bit, 6.0 MP 4.8\u00a0MB", "")]


@browser
def test_the_label_can_be_read_on_every_grey_and_has_its_line_where_one_looks(page):
    named(page, bad=(2,))
    light = lambda c: sum(k * ((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for k, x in zip((0.2126, 0.7152, 0.0722), (v / 255 for v in c)))
    rgb = lambda s: [float(x) for x in re.findall(r"[\d.]+", s)[:3]]
    for theme in ("dark", "light"):
        for around in ("dark", "mid", "light"):
            page.js(f"App.state.settings.around = '{around}'; theme('{theme}')")
            ground, *tags = page.js("[getComputedStyle($('#grid')).backgroundColor, ...$$('#grid .tag, #grid .bits, #grid .word').map(t => getComputedStyle(t).color)]")
            for c in tags:
                a, b = sorted((light(rgb(ground)), light(rgb(c))))
                assert (b + 0.05) / (a + 0.05) >= 4.5, (theme, around, c)
    page.js("App.state.settings.around = ''; theme('dark')")
    line = lambda: page.js("$$('#grid .tag').map(t => +getComputedStyle(t, '::after').opacity)")
    page.move(5, 5)
    page.js("document.activeElement?.blur()")
    assert set(line()) == {0}
    x, y = page.js("(() => { const r = $$('#grid .cell .pic')[1].getBoundingClientRect(); return [r.x + 20, r.y + 20]; })()")
    page.move(x, y)
    assert [o > 0 for o in line()] == [n == 1 for n in range(len(NAMED))]
    page.move(5, 5)
    page.js("Grid.to('n3')")
    page.key("Tab", code=9)
    page.js("$$('#grid .cell')[3].focus({ focusVisible: true })")
    assert [o > 0 for o in line()] == [n == 3 for n in range(len(NAMED))]
    page.js("document.activeElement.blur(); $('#grid').style.setProperty('--tag-line', 1)")
    assert min(line()) > 0                                                        # one variable, and all have it
    page.js("$('#grid').style.removeProperty('--tag-line')")


# --- the bits, under the label -------------------------------------------------------------------------------------------

def files_of_all_depths(d):
    """{name: the depth the file itself names}."""
    from PIL import Image
    import imagecodecs
    a, out = np.arange(48 * 64 * 3, dtype=np.uint16).reshape(48, 64, 3) * 7, {}

    def tiff(name, bits, x, **k):
        tifffile.imwrite(d / name, x, **k)
        out[name] = bits
    tiff("sixteen.tif", 16, a, photometric="rgb")
    tiff("eight.tif", 8, (a >> 8).astype(np.uint8), photometric="rgb")
    tiff("float.tif", 32, (a / 65535).astype(np.float32), photometric="rgb")
    tiff("one.tif", 1, a[..., 0] > 9000, photometric="minisblack")
    with tifffile.TiffWriter(d / "pages.tif") as t:                               # two pages: the first one counts
        t.write(a, photometric="rgb")
        t.write((a >> 8).astype(np.uint8), photometric="rgb")
    out["pages.tif"] = 16
    for name, bits, x in (("colour16.png", 16, a), ("colour8.png", 8, (a >> 8).astype(np.uint8)), ("grey16.png", 16, a[..., 0]), ("alpha16.png", 16, np.dstack([a, a[..., 0]]))):
        (d / name).write_bytes(imagecodecs.png_encode(np.ascontiguousarray(x)))
        out[name] = bits
    Image.fromarray(a[..., 0] > 9000).save(d / "one.png")
    Image.fromarray((a >> 8).astype(np.uint8)).quantize(4).save(d / "palette.png", bits=2)
    out |= {"one.png": 1, "palette.png": 2}
    for name, bits, x in (("sixteen.jxl", 16, a), ("eight.jxl", 8, (a >> 8).astype(np.uint8))):
        (d / name).write_bytes(imagecodecs.jpegxl_encode(np.ascontiguousarray(x), lossless=True))
        out[name] = bits
    (d / "broken.tif").write_bytes(b"II*\0 no photo")
    (d / "broken.png").write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0")
    return out | {"broken.tif": 0, "broken.png": 0}


def test_the_depth_is_the_files_own_and_each_file_is_opened_once(tmp_path):
    want = files_of_all_depths(tmp_path)
    opens, on = [], [True]
    sys.addaudithook(lambda what, args: opens.append(str(args[0])) if on[0] and what == "open" and str(args[0]).startswith(str(tmp_path)) else None)
    got = {}
    for name in want:
        it = library.Item(name, str(tmp_path / name), "", 1)
        assert it.public()["bits"] == 0                                           # not known yet is no number
        opens.clear()
        it.read_facts()
        got[name] = it.bits
        assert len(opens) == 1, (name, opens)
    on[0] = False
    assert got == want


DEPTHS = [("tiff", 16, "16-bit", "16 bits"), ("tiff", 8, "8-bit", "8 bits"), ("tiff", 32, "32-bit", "32 bits"), ("tiff", 1, "1-bit", "1 bit"), ("png", 16, "16-bit", "16 bits"),
          ("png", 8, "8-bit", "8 bits"), ("jxl", 16, "", ""), ("jxl", 0, "", ""), ("jpeg", 8, "", ""), ("tiff", 0, "", "")]      # (a JXL only with its word: below)


def with_bits(page, size=200, w=3000, h=2000, depths=DEPTHS, **more):
    named(page, w, h, size, names=[(f"photo_{n}.x", d[0]) for n, d in enumerate(depths)])
    page.js(f"(() => {{ const d = {json.dumps([d[1] for d in depths])}; App.photos = {{...App.photos, items: App.photos.items.map((i, n) => ({{...i, bits: d[n], ...{json.dumps(more)}}}))}}; Photos.render(); }})()")


@browser
def test_the_bits_of_what_can_have_more_than_eight(page):
    say = lambda: page.js("$$('#grid .cell[data-id]').map(c => $('.bits', c)?.textContent || '')")
    for lang, k in (("en", 2), ("pt", 3)):
        page.js(f"language('{lang}')")
        with_bits(page)
        assert say() == [d[k] for d in DEPTHS]
    page.js("language('en')")
    with_bits(page, ok=False, w=0)                                                # a float TIFF: jxl-photo does not take it, and its header says why
    assert say()[2] == "32-bit" and say()[9] == ""
    with_bits(page, unread=True)                                                  # the header is good and the picture is not: nothing is promised
    assert set(say()) == {""}


@browser
def test_the_bits_come_when_they_are_known_and_go_with_the_photo(page):
    with_bits(page, depths=[("tiff", 0, "", "")])
    assert page.js("$('#grid .bits')?.textContent || ''") == ""
    page.js("App.photos = {...App.photos, items: App.photos.items.map(i => ({...i, bits: 16}))}; Photos.render()")
    assert page.js("$('#grid .bits').textContent") == "16-bit" and "16-bit" in page.js("$('#grid .cell').getAttribute('aria-label')")
    page.js("$('#grid .cell').dataset.kept = 1; Photos.render()")
    assert page.js("$('#grid .cell').dataset.kept") == "1"


@browser
@pytest.mark.parametrize("size,win,scale", [(80, (1000, 640), 1), (200, (1000, 640), 1), (1200, (1920, 1040), 1), (80, (500, 320), 2), (200, (960, 520), 2)])
def test_the_bits_stand_under_the_label(page, size, win, scale):
    page.resize(*win, scale)
    try:
        for lang in ("en", "pt"):
            page.js(f"language('{lang}')")
            for w, h in ((3000, 2000), (900, 9000)):
                with_bits(page, size, w, h)
                got = page.js("""$$('#grid .cell[data-id]').map(c => { const r = e => e.getBoundingClientRect(), b = $('.bits', c), f = r($('.facts', c)), tag = $('.tag', c), mb = $('.facts .mb', c), seen = e => !!e && r(e).top < f.bottom - 3 && r(e).bottom > f.top + 3, st = e => getComputedStyle(e);
                    return { has: !!b, bits: seen(b), mp: seen($('.facts .mp', c)), mb: seen(mb) && mb.scrollWidth <= mb.clientWidth + 1 && r(mb).right <= r(c).right + 1, right: b && Math.abs(r(b).right - r(tag).right), over: seen(b) && r(b).left < r(mb).right + 3,
                             colour: !b || st(b).color === st(tag).color, lighter: !b || +st(b).fontWeight < +st(tag).fontWeight, inside: f.bottom <= r(c).bottom + 1 }; })""")
                for g in got:
                    assert g["mb"] and g["inside"] and g["colour"] and g["lighter"] and not g["over"], g
                    assert not g["bits"] or g["right"] < 2, g
                    assert not g["mp"] or not g["has"] or g["bits"], g            # the MP go before the bits do
    finally:
        page.js("language('en')")
        page.resize(1440, 900)


@browser
def test_the_mp_that_find_no_room_are_said_when_one_points_at_the_size(page):
    with_bits(page, 80, 2000, 3000, [("tiff", 16, "", "")])
    assert page.js("(() => { const m = $('#grid .cell[data-id] .much'); return [m.title.startsWith('6.0 MP, '), m.title.endsWith($('.mb', m).textContent)]; })()") == [True, True]


@browser
def test_the_mp_go_first_then_the_bits_and_the_size_stays(page):
    def one(size):
        with_bits(page, size, 2000, 2000, [("tiff", 16, "", "")] * 40)
        return tuple(page.js("(() => { const c = $('#grid .cell[data-id]'), f = $('.facts', c).getBoundingClientRect(); return ['.mp', '.mb', '.bits'].map(k => { const r = $(k, c).getBoundingClientRect(); return r.top < f.bottom - 3 && r.bottom > f.top + 3; }); })()"))
    page.js("Grid.LEASTWAS = Grid.LEAST; Grid.LEAST = 40")                        # narrower than they ever get, to see the end of it
    try:
        assert [k for k, _ in itertools.groupby(one(s) for s in range(260, 40, -4))] == [(True, True, True), (False, True, True), (False, True, False)]
    finally:
        page.js("Grid.LEAST = Grid.LEASTWAS")


@browser
def test_the_line_stays_around_the_format_alone(page):
    with_bits(page)
    x, y = page.js("(() => { const r = $('#grid .cell .pic').getBoundingClientRect(); return [r.x + 20, r.y + 20]; })()")
    page.move(x, y)
    a = page.js("(() => { const c = $('#grid .cell'), t = $('.tag', c).getBoundingClientRect(), b = $('.bits', c).getBoundingClientRect(); return [+getComputedStyle($('.tag', c), '::after').opacity, getComputedStyle($('.bits', c), '::after').content, b.top - (t.bottom + 1)]; })()")
    assert a[0] > 0 and a[1] == "none" and a[2] >= 0                              # and the line does not run into them
    page.move(5, 5)


# --- the word of a JXL ----------------------------------------------------------------------------------------------------

WORDS = [(("pixels", "lossless", 16), "lossless  16-bit", "sem perdas · 16 bits"), (("pixels", "lossless", 8), "lossless  8-bit", "sem perdas · 8 bits"), (("pixels", "lossless", 0), "lossless", "sem perdas"),
         (("pixels", "lossy", 16), "lossy", "com perdas"), (("jpeg", "", 8), "JPEG inside", "contém JPEG"), (("pixels", "", 16), "", ""), (("", "", 16), "", ""), (("unread", "", 16), "", "")]


# With the distance: only where the file proves it (probe.py: made).
MADE = [(("pixels", "lossy", 0, [0.1, 1]), "lossy d0.1", "com perdas · d0.1"), (("pixels", "lossy", 0, [0.125, 2]), "lossy d0.125", "com perdas · d0.125"), (("pixels", "lossy", 0, "?"), "lossy", "com perdas"), (("pixels", "lossy", 0, None), "lossy", "com perdas")]
# A TIFF's: only what the encoder itself takes for a scan (treat).
GUESS = [(("scan", "", 16), "film scan?  16-bit", "scan de filme? · 16 bits")]
FILM = [(("scan", "", 16), "film scan  16-bit", "scan de filme · 16 bits"), (("scan", "", 8), "film scan  8-bit", "scan de filme · 8 bits"), (("scan", "", 0), "film scan", "scan de filme"),
        (("", "", 16), "16-bit", "16 bits"), (("8bit", "", 8), "8-bit", "8 bits")]


def with_words(page, size=300, w=3000, h=2000, words=WORDS, **more):
    kind, end = ("tiff", "tif") if words[0] in FILM + GUESS else ("jxl", "jxl")
    more = {"guess": words[0] in GUESS, **more}
    named(page, w, h, size, names=[(f"photo_{n}.{end}", kind) for n in range(len(words))])
    page.js(f"(() => {{ const d = {json.dumps([x[0] for x in words])}; App.photos = {{...App.photos, items: App.photos.items.map((i, n) => ({{...i, treat: d[n][0], stored: d[n][1], bits: d[n][2], made: d[n][3] ?? null, ...{json.dumps(more)}}}))}}; Photos.render(); }})()")


@browser
def test_a_jxl_says_how_its_picture_is_stored(page):
    say = lambda: page.js("$$('#grid .cell[data-id]').map(c => $('.stored', c)?.textContent || $('.bits', c)?.textContent || '')")
    for lang, k in (("en", 1), ("pt", 2)):
        page.js(f"language('{lang}')")
        with_words(page)
        assert say() == [x[k] for x in WORDS]
        titles = page.js("$$('#grid .cell[data-id]').map(c => $('.stored', c)?.title || '')")
        assert [bool(x) for x in titles] == [x[0][1] == "lossless" or x[0][0] == "jpeg" for x in WORDS]                   # what "lossless" speaks of, and what the JPEG inside is
        assert titles[4] == {"en": "The original JPEG file is kept whole in this JXL and can be restored, byte for byte.", "pt": "O arquivo JPEG original está guardado inteiro neste JXL e pode voltar idêntico, byte por byte."}[lang]
        assert {"en": "made from may have been lossy", "pt": "pode ter tido perda"}[lang] in page.js("$('#grid .stored').title")
        assert page.js("$('#grid .cell').getAttribute('aria-label')") == {"en": "photo_0.jxl, JXL, lossless, 16-bit, 6.0 MP  4.8\u00a0MB", "pt": "photo_0.jxl, JXL, sem perdas, 16 bits, 6,0 MP  4,8\u00a0MB"}[lang]
    page.js("language('en')")
    with_words(page, unread=True)
    assert set(say()) == {""}


@browser
def test_a_lossy_jxl_says_its_distance_and_what_the_number_means(page):
    say = lambda: page.js("$$('#grid .cell[data-id]').map(c => $('.stored', c)?.textContent || '')")
    for lang, k in (("en", 1), ("pt", 2)):
        page.js(f"language('{lang}')")
        with_words(page, words=MADE)
        assert say() == [x[k] for x in MADE]
        what = {"en": "Distance {}: the lower the number, the closer to the original. 0 is lossless.", "pt": "Distância {}: quanto menor o número, mais perto do original. 0 é sem perdas."}[lang]
        num = lambda d: d.replace(".", ",") if lang == "pt" else d
        assert page.js("$$('#grid .stored').map(c => c.title)") == [what.format(num("0.1")), what.format(num("0.125")) + {"en": " Its notes name 2 compressions with loss; this was the last.", "pt": " As anotações dele citam 2 compressões com perdas; esta foi a última."}[lang],
                                                                    {"en": "The distance noted in this file can't be confirmed, so it is not shown.", "pt": "A distância anotada neste arquivo não pode ser confirmada, então não é mostrada."}[lang], ""]
        assert page.js("$('#grid .cell').getAttribute('aria-label')") == {"en": "photo_0.jxl, JXL, lossy, distance 0.1, 6.0 MP  4.8\u00a0MB", "pt": "photo_0.jxl, JXL, com perdas, distância 0,1, 6,0 MP  4,8\u00a0MB"}[lang]
    page.js("language('en')")
    with_words(page, words=[(("jpeg", "", 0, [0.1, 1]), "", ""), (("pixels", "lossless", 8, [0.1, 1]), "", "")])           # never beside another word
    assert say() == ["JPEG inside", "lossless  8-bit"]


@browser
def test_the_distance_comes_after_the_picture_and_nothing_jumps(page):
    places = """$$('#grid .cell[data-id]').map(c => [c, $('.name', c), $('.tag', c), $('.mp', c), $('.mb', c)].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }))"""
    with_words(page, words=[MADE[3], MADE[3]])
    was = page.js(places)
    page.js("(() => { const p = App.photos; emit('words', {id: p.id, words: {[p.items[0].id]: ['lossy', 0, [0.1, 1]], [p.items[1].id]: ['lossy', 0, '?']}}); })()")
    assert page.js("$$('#grid .stored').map(c => c.textContent)") == ["lossy d0.1", "lossy"] and page.js("$$('#grid .stored').map(c => !!c.title)") == [True, True]
    assert np.abs(np.array(was) - np.array(page.js(places))).max() < 0.6


@browser
def test_the_links_say_what_they_do(page):
    page.js("go('photos')")
    want = {"en": ["Open a folder", "Pick photos"], "pt": ["Abrir uma pasta", "Escolher fotos"]}
    said = {"en": ("3 of these JXLs can be restored to the original JPEG, byte for byte.", "1 of these JXLs can be restored to the original JPEG, byte for byte."), "pt": ("3 destes JXLs podem voltar ao JPEG original, byte por byte.", "1 destes JXLs pode voltar ao JPEG original, byte por byte.")}
    try:
        for size, scale in (((1440, 900), 1), ((960, 520), 2), ((500, 320), 2)):
            page.resize(*size, scale)
            for lang in ("en", "pt"):
                for large in ("false", "true"):
                    page.js(f"language('{lang}'); textSize({large})")
                    for n in (3, 1):
                        with_words(page, words=[WORDS[4]] * n + [WORDS[5]])
                        page.js(f"App.photos.kinds.jxl.jpeg = {n}; Photos.render()")
                        assert said[lang][n == 1] in page.js("$$('#found .note').map(x => x.textContent)")
                    got = page.js("$$('#found .links .link').map(b => { const r = b.getBoundingClientRect(), p = $('#found').getBoundingClientRect(); return [b.textContent, r.left >= p.left && r.right <= p.right + 1 && r.bottom <= p.bottom + 1 && b.scrollWidth <= b.clientWidth + 1 && r.height < 40]; })")
                    assert got == [[w, True] for w in want[lang]], (size, lang, large, got)
    finally:
        page.js("language('en'); textSize(false)")
        page.resize(1440, 900)


@browser
def test_other_files_are_of_the_folder_only_where_there_is_one(page):
    try:
        for folder, n, en, pt in ((True, 2, "2 other files in there are not photos of these kinds.", "Outros 2 arquivos da pasta não são fotos compatíveis."), (True, 1, "1 other file in there is not a photo of these kinds.", "Outro arquivo da pasta não é uma foto compatível."),
                                  (False, 2, "2 other files in there are not photos of these kinds.", "Outros 2 arquivos não são fotos compatíveis."), (False, 1, "1 other file in there is not a photo of these kinds.", "Outro arquivo não é uma foto compatível.")):
            for lang, want in (("en", en), ("pt", pt)):
                page.js(f"language('{lang}')")
                with_words(page)
                page.js(f"App.photos.other = {n}; App.photos.is_folder = {str(folder).lower()}; Photos.render()")
                assert want in page.js("$$('#found .note').map(x => x.textContent)")
    finally:
        page.js("language('en')")


@browser
def test_the_bar_below_the_photos_fits(page):
    page.js("go('photos')")
    try:
        for size, scale in (((1440, 900), 1), ((1000, 640), 1), ((960, 520), 2), ((500, 320), 2)):
            page.resize(*size, scale)
            for lang, word in (("en", "Fill the page"), ("pt", "Preencher a página")):
                for large in ("false", "true"):
                    page.js(f"language('{lang}'); textSize({large})")
                    with_words(page)
                    got = page.js("(() => { const b = $('#grid-fill'), r = b.getBoundingClientRect(), p = $('#grid-bar').getBoundingClientRect(); return [b.textContent.trim(), r.right <= p.right + 1, b.scrollWidth <= b.clientWidth + 1, r.height, p.width]; })()")
                    assert got[0] == word and got[2], (size, lang, large, got)
                    assert got[1] or got[4] < 260, (size, lang, large, got)                # (at 200 % in the smallest window nothing of it has room, in either language)
    finally:
        page.js("language('en'); textSize(false)")
        page.resize(1440, 900)


@browser
def test_a_film_scan_says_so(page):
    say = lambda: page.js("$$('#grid .cell[data-id]').map(c => $('.stored', c)?.textContent || $('.bits', c)?.textContent || '')")
    for lang, k in (("en", 1), ("pt", 2)):
        page.js(f"language('{lang}')")
        with_words(page, words=FILM, scan_d=0)
        assert say() == [x[k] for x in FILM]
        titles = page.js("$$('#grid .cell[data-id]').map(c => $('.stored', c)?.title || '')")
        assert [bool(x) for x in titles] == [True, True, True, False, False]
        # What the encoder gives a scan: without loss, the number of the user's own settings, or nothing where it is not known.
        known = {"en": "JXL Photo recognised this TIFF as a film scan", "pt": "O JXL Photo reconheceu este TIFF como scan de filme"}[lang]
        guess = {"en": "This TIFF does not say which camera or program it came from, so JXL Photo treats it like a film scan", "pt": "Este TIFF não diz de que câmera ou programa veio, então o JXL Photo o trata como scan de filme"}[lang]
        free = {"en": ": its master is lossless, whatever the distance.", "pt": ": o master dele fica sem perdas, seja qual for a distância."}[lang]
        at = {"en": ": its master is made at distance 0.125, as your JXL Photo settings say.", "pt": ": o master dele é feito na distância 0,125, como dizem as suas configurações do JXL Photo."}[lang]
        assert titles[0] == known + free
        for d, end in ((0, free), (0.125, at), (None, ".")):
            for g, start in ((False, known), (True, guess)):
                with_words(page, words=FILM, scan_d=d, guess=g)
                assert page.js("$('#grid .stored').title") == start + end
                word = page.js("[$('#grid .word').textContent, $('#grid .cell').getAttribute('aria-label').split(', ')[2], $('#grid .stored').textContent]")
                q = "?" if g else ""
                assert word == {"en": [f"film scan{q}", f"film scan{q}", f"film scan{q}  16-bit"], "pt": [f"scan de filme{q}", f"scan de filme{q}", f"scan de filme{q} · 16 bits"]}[lang]
        with_words(page, words=FILM, scan_d=0)
        assert page.js("$('#grid .cell').getAttribute('aria-label')") == {"en": "photo_0.tif, TIFF, film scan, 16-bit, 6.0 MP  4.8\u00a0MB", "pt": "photo_0.tif, TIFF, scan de filme, 16 bits, 6,0 MP  4,8\u00a0MB"}[lang]
    page.js("language('en')")
    with_words(page, words=FILM, unread=True)
    assert set(say()) == {""}
    with_words(page, words=FILM, ok=False)                                        # its header was read: the bits, in grey, and no word
    assert say() == ["16-bit", "8-bit", "", "16-bit", "8-bit"]
    named(page, names=[("scan_film.jpg", "jpeg"), ("film scan.png", "png"), ("scan.jxl", "jxl")])      # never from a name, nor for another kind
    page.js("App.photos = {...App.photos, items: App.photos.items.map(i => ({...i, treat: 'scan'}))}; Photos.render()")
    assert "film scan" not in "".join(page.js("$$('#grid .facts').map(c => c.textContent)"))


@browser
def test_the_word_of_a_scan_comes_later_and_nothing_jumps(page):
    places = """$$('#grid .cell[data-id]').map(c => [c, $('.name', c), $('.tag', c), $('.mp', c), $('.mb', c)].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }))"""
    ends = "$$('#grid .cell[data-id]').map(c => { const r = $('.bits', c).getBoundingClientRect(); return [r.right, r.top + r.height / 2]; })"
    for large in (False, True):
        page.js(f"textSize({str(large).lower()})")
        with_words(page, words=FILM[:2])
        page.js("App.photos = {...App.photos, items: App.photos.items.map(i => ({...i, treat: ''}))}; Photos.render()")
        was = page.js(places), page.js(ends)
        page.js("App.photos = {...App.photos, items: App.photos.items.map(i => ({...i, treat: 'scan'}))}; Photos.render()")
        assert page.js("$$('#grid .word').length") == 2
        now = page.js(places), page.js(ends)
        assert np.abs(np.array(was[0]) - np.array(now[0])).max() < 0.6 and np.abs(np.array(was[1]) - np.array(now[1])).max() < 0.6, (was, now)
    page.js("textSize(false)")


@browser
@pytest.mark.parametrize("words", [WORDS, FILM, GUESS * 3, MADE[:3]], ids=["jxl", "film", "guess", "made"])
@pytest.mark.parametrize("size,win,scale", [(80, (1000, 640), 1), (200, (1000, 640), 1), (1200, (1920, 1040), 1), (80, (500, 320), 2), (200, (960, 520), 2)])
def test_the_word_stands_under_the_label(page, size, win, scale, words):
    page.resize(*win, scale)
    try:
        for lang, large in (("en", False), ("pt", False), ("en", True), ("pt", True)):
            page.js(f"language('{lang}'); textSize({str(large).lower()})")
            if page.js("$('#grid').clientWidth") < 120:
                assert large and win[0] <= 500                                    # no photo is laid out there, with or without words
                continue
            for w, h in ((3000, 2000), (900, 9000)):
                with_words(page, size, w, h, words)
                got = page.js("""$$('#grid .cell[data-id]').filter(c => $('.stored', c)).map(c => { const r = e => e.getBoundingClientRect(), f = r($('.facts', c)), w = $('.word', c), tag = $('.tag', c), end = r($('.stored', c)), seen = e => !!e && r(e).top < f.bottom - 3 && r(e).bottom > f.top + 3, mb = $('.mb', c);
                    return { word: seen(w) && r(w).left >= f.left - 1 && r(w).right <= f.right + 1, right: Math.abs(end.right - r(tag).right), over: seen(mb) && r(mb).right > r(w).left - 3, colour: getComputedStyle(w).color === getComputedStyle(tag).color, inside: f.bottom <= r(c).bottom + 1 }; })""")
                assert len(got) == (5 if words is WORDS else 3)
                for g in got:
                    assert g["word"] and g["right"] < 2 and not g["over"] and g["colour"] and g["inside"], (lang, large, g)
    finally:
        page.js("language('en'); textSize(false)")
        page.resize(1440, 900)


@browser
def test_words_that_come_later_touch_nothing_else(page):
    with_words(page, words=[(("pixels", "", 0), "", ""), (("jpeg", "", 0), "", ""), (("pixels", "", 0), "", "")])
    say = lambda: page.js("$$('#grid .cell[data-id]').map(c => $('.stored', c)?.textContent || $('.bits', c)?.textContent || '')")
    assert say() == ["", "JPEG inside", ""]
    page.js("""(() => { window.seen = 0; on('chosen', () => window.seen++); window.cells = $$('#grid .cell[data-id]'); window.facts = cells.map(c => $('.facts', c).firstChild);
        Photos.news = {...App.photos, items: App.photos.items.map(i => ({...i}))}; })()""")
    page.js("emit('words', {id: 'another folder', words: {[App.photos.items[0].id]: ['lossy', 0]}})")
    assert say() == ["", "JPEG inside", ""]
    page.js("emit('words', {id: App.photos.id, words: {[App.photos.items[0].id]: ['lossless', 16], 'no such photo': ['lossy', 0]}})")
    assert say() == ["lossless  16-bit", "JPEG inside", ""]
    assert page.js("[window.seen, $$('#grid .cell[data-id]').every((c, n) => c === cells[n]), $('.facts', cells[1]).firstChild === facts[1], $('.facts', cells[2]).firstChild === facts[2]]") == [0, True, True, True]
    # The answer that opened the folder can come after them (Photos.set): the words are in what it takes instead.
    assert page.js("Photos.news.items[0].stored + Photos.news.items[0].bits") == "lossless16"
    page.js("Photos.render()")
    assert say() == ["lossless  16-bit", "JPEG inside", ""]


@browser
def test_no_other_page_writes_into_the_photos(page):
    """Seen in a picture: Compare writes a sentence into the first ".how" it finds, which was here."""
    with_words(page)
    was = page.js("$$('#grid .cell[data-id]').map(c => c.textContent)")
    page.js("Compare.paint(); Compare.words(); Convert.render(); about(); Programs.render(); runbar(); strips(); applyWords(); go('settings'); go('history'); go('photos')")
    assert page.js("$$('#grid .cell[data-id]').map(c => c.textContent)") == was


@browser
def test_all_second_lines_stand_at_one_height(page):
    named(page, 3000, 2000, 200, names=[("a.tif", "tiff"), ("b.jxl", "jxl"), ("c.jpg", "jpeg")])
    page.js("App.photos = {...App.photos, items: App.photos.items.map(i => ({...i, treat: 'pixels', stored: 'lossless', bits: 16}))}; Photos.render()")
    y = page.js("$$('#grid .cell[data-id]').map(c => ['.mb', '.mp'].map(k => $(k, c).getBoundingClientRect().top - $('.name', c).getBoundingClientRect().top)).flat()")
    assert max(y) - min(y) < 0.6, y


@browser
@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("large", [False, True])
@pytest.mark.parametrize("word", [WORDS[0], FILM[0], GUESS[0], MADE[0]], ids=["jxl", "film", "guess", "made"])
def test_the_word_stays_longest(page, lang, large, word):
    def one(size):
        with_words(page, size, 2000, 2000, [word] * 40)
        return tuple(page.js("(() => { const c = $('#grid .cell[data-id]'), f = $('.facts', c).getBoundingClientRect(); return ['.mp', '.bits', '.mb', '.word'].map(k => { const r = $(k, c).getBoundingClientRect(); return r.top < f.bottom - 3 && r.bottom > f.top + 3; }); })()"))
    page.js(f"language('{lang}'); textSize({str(large).lower()}); Grid.LEASTWAS = Grid.LEAST; Grid.LEAST = 40")
    try:
        got = [k for k, _ in itertools.groupby(one(s) for s in range(300, 44, -3))]
        # Without room for the size beside the word, the bits may stand in it for some pixels more: they take it from nobody.
        assert [k for k in got if k != (False, True, False, True)] == [(True,) * 4, (False, True, True, True), (False, False, True, True), (False, False, False, True)]
        assert (False, True, False, True) not in got[:3]
    finally:
        page.js("language('en'); textSize(false); Grid.LEAST = Grid.LEASTWAS")


@browser
def test_a_cell_is_as_high_as_before(page):
    """What stands under a photo, as it was without the label (measured on the commit before)."""
    for large, was in ((False, 44), (True, 50)):
        page.js(f"textSize({str(large).lower()})")
        named(page)
        assert abs(page.js("(() => { const s = Grid.spots[0]; return s.h - parseFloat($('.pic', s.c).style.height); })()") - was) < 0.5
    page.js("textSize(false)")


@browser
def test_first_quickly_then_as_large_as_it_is_shown(tmp_path):
    y, x = np.mgrid[0:2400, 0:3600]
    a = np.stack([x * 18, y * 27, (x + y) * 10], -1).astype(np.uint16)
    for n in range(24):
        tifffile.imwrite(tmp_path / f"{n:02}.tif", a[:, :, ::-1] if n % 2 else a, photometric="rgb", software="Capture One", compression="deflate" if n == 1 else None)
    data = tmp_path.with_name("data of it")
    data.mkdir()
    (data / "settings.json").write_text(json.dumps({"grid": 500}), "utf-8")        # as it was chosen another day
    with drive.Session([tmp_path], data=data, size=(1440, 900), scale=2) as s:
        s.wait("App.photos?.done", 60)
        assert s.js("Grid.h") == 500
        need = "Grid.spots.filter(p => p.y < $('#grid').clientHeight)"
        s.wait(f"{need}.every(p => $('img', p.c).naturalWidth >= Math.min(2400, p.long * 2 * .95))", 60)
        assert s.js(f"{need}.length") >= 2 and s.js("$('img', Grid.spots.at(-1).c).src") == ""     # what nobody looks at is not made
        assert s.js("getComputedStyle($('.cell img')).objectFit") == "fill"
        s.js("$('#grid').scrollTop = 1e6")
        s.wait("(Grid.spots.at(-1).c.size || 0) >= 1440", 60)
        s.wait("!Grid.spots[0].c.size && $('img', Grid.spots[0].c).naturalWidth === 360", 20)     # far away the small one is enough
        assert s.js("Grid.spots.filter(p => p.c.size).length") <= 8
        assert not s.log


def test_larger_pictures_are_the_same_photo(tmp_path):
    from PIL import Image
    y, x = np.mgrid[0:1800, 0:2700]
    a = np.stack([x * 24, y * 36, 65535 - x * 24], -1).astype(np.uint16)
    big = {"plain.tif": dict(), "packed.tif": dict(compression="deflate"), "be.tif": dict(byteorder=">"), "turned.tif": dict(extratags=[(274, 3, 1, 6, True)])}
    for n, k in big.items():
        tifffile.imwrite(tmp_path / n, a, photometric="rgb", **k)
    tifffile.imwrite(tmp_path / "grey.tif", a[:, :, 0], photometric="minisblack")
    Image.fromarray((a >> 8).astype(np.uint8)).save(tmp_path / "a.jpg", quality=95)
    for n in (*big, "grey.tif", "a.jpg"):
        it = library.Item(n, str(tmp_path / n), "", 1)
        small = Image.open(io.BytesIO(it.thumb())).convert("RGB")
        for size in library.SIZES:
            p = Image.open(io.BytesIO(it.picture(size)))
            long = min(size, 2700)
            assert max(p.size) == long and (p.size[0] > p.size[1]) == (n != "turned.tif"), (n, size)
            d = np.abs(np.asarray(p.convert("RGB").resize(small.size, Image.LANCZOS), float) - np.asarray(small, float))
            assert d.mean() < 2.5, (n, size, d.mean())


def test_smaller_is_the_mean_of_each_square():
    r = np.random.default_rng(3)
    for shape, size in (((900, 1300, 3), 200), ((901, 1303), 100), ((40, 5000, 4), 300), ((3, 3, 3), 360)):
        a = r.integers(0, 65536, shape, np.uint16)
        got = library._shrunk(a.astype(">u2"), size)
        k = min(max(1, max(shape[:2]) * 2 // (size * 3)), *shape[:2])
        h, w = shape[0] // k, shape[1] // k
        b = a[:h * k, :w * k].reshape(h, k, w, k, -1).astype(float).mean((1, 3))[..., :3]
        assert got.dtype == np.uint16 and np.abs(got.reshape(h, w, -1) - b).max() <= 0.51


def test_a_picture_that_cannot_be_made(tmp_path, monkeypatch):
    f = tmp_path / "bad.tif"
    f.write_bytes(b"II*\0" + b"\0" * 50)
    it = library.Item("bad", str(f), "", 1)
    assert it.picture(720) == b"" and not it.unread and it.thumb() == b"" and it.unread
    good = library.Item("good", str(tmp_path / "x.jxl"), "", 1)
    monkeypatch.setattr(library.work, "there", lambda: False)          # it was the folder for passing files that went, not the photo
    assert good.thumb() == b"" and not good.unread


def test_the_larger_ones_do_not_fill_the_memory():
    k = library._Larger(1000)
    for n in range(20):
        k.keep(n, b"x" * 300)
        k.get(0)
    assert list(k.have) == [18, 0, 19] or list(k.have) == [0, 18, 19] or (len(k.have) == 3 and 0 in k.have)
    k.keep("big", b"x" * 5000)
    assert list(k.have) == ["big"]


def test_the_page_and_the_server_know_the_same_sizes():
    text = (paths.WEB_DIR / "grid.js").read_text("utf-8")
    assert json.loads(re.search(r"LARGER: (\[.*?\])", text)[1]) == list(library.SIZES)
    assert re.search(r"LOW: (\d+), HIGH: (\d+)", text).groups() == (str(server.LEAST), str(server.MOST))


# --- the Settings page -----------------------------------------------------------------------------------------

STATE = {"chosen": "", "at": "C:\\Users\\Somebody\\AppData\\Local\\jxl-photo-gui\\cache", "usual": True, "why": "", "used": 5e9, "theirs": 0, "free": 2e11,
         "drive": "C:", "turns": False, "busy": False, "data": "C:\\Users\\Somebody\\AppData\\Local\\jxl-photo-gui", "sync": None}
SYNC = {"staging": [{"path": "E:\\temp_jxl", "presets": ["MASTERS", "SRGB"], "there": True, "free": 3e11, "drive": "E:"}, {"path": "", "presets": ["JPEG"], "there": False, "free": 0, "drive": ""}],
        "temp": [{"path": "F:\\gone", "presets": ["MASTERS", "SRGB", "JPEG"], "there": False, "free": 0, "drive": "F:"}], "reading": False, "n": 3}


def show(page, **more):
    page.js("window.ask ??= Settings.load; Settings.load = () => {}; go('settings')")
    page.js(f"Settings.w = {json.dumps({**STATE, **more})}; Settings.bad = Settings.done = Settings.doing = ''; Settings.box()")


@browser
@pytest.mark.parametrize("lang", ["en", "pt"])
@pytest.mark.parametrize("size", [(1440, 900), (1000, 640)])
def test_every_choice_has_its_sentence_and_fits(page, lang, size):
    page.resize(*size)
    page.js(f"language('{lang}')")
    for large in ("false", "true"):
        page.js(f"textSize({large})")
        show(page, sync=SYNC, chosen="D:\\" + "a long name " * 7, at="D:\\" + "a long name " * 7, usual=False, theirs=1e9)
        lines = page.js("$$('#st .line').map(l => [$('.label b', l).textContent, $('.label small', l)?.textContent || ''])")
        assert len(lines) >= 11 and all(a and b.endswith((".", "”.")) for a, b in lines), lines
        assert page.js("$$('#st, #st *, #st-nav').filter(e => e.scrollWidth > e.clientWidth + 1 && e.clientWidth && getComputedStyle(e).display !== 'inline').map(e => e.className + e.id + e.textContent.slice(0, 40))") == []
    page.js("textSize(false)")
    # words of the trade only between quotation marks, after what they mean
    text = page.js("$('#settings').innerText")
    show(page)
    alone = page.js("$('#settings').innerText")
    assert "undefined" not in text and not re.search(r"\b(staging|temp|temp_dir|cache|path)\b", re.sub(r"“[^”]*”|[A-Z]:\\\S*", "", alone), re.I)
    assert "staging" not in alone and "“staging”" in text
    page.js("language('en')")
    page.resize(1440, 900)


@browser
def test_the_parts_are_found(page):
    page.js("language('en')")
    show(page, sync=SYNC)
    for part in ("work", "kit", "data", "tools", "look"):
        page.js(f"$('#st-nav [data-to={part}]').click()")
        assert page.js("$('#st-nav .on').dataset.to") == part
        assert -1 < page.js(f"$('#st-{part}').getBoundingClientRect().top - $('#st').getBoundingClientRect().top") < 2, part
    time.sleep(0.4)
    page.js("$('#st').scrollTop = $('#st-work').offsetTop; settled()")
    time.sleep(0.1)
    assert page.js("$('#st-nav .on').dataset.to") == "work"
    page.js("go('photos'); go('settings')")
    page.key("Escape", code=27)
    assert page.js("App.screen") == "photos"


@browser
def test_which_version_is_which(page):
    v = paths.version()
    page.js("language('en'); Convert.run = null; busyMark()")
    assert page.js("[document.title, $('.version').textContent]") == [f"JXL Photo {v}", v]
    page.wait("App.about?.version", 60)
    page.js("window.kit = Today.s")
    say = lambda s: page.js(f"Today.s = {{...kit, ...{json.dumps(s)}}}; about(); [$$('#versions div').map(d => d.innerText.replace(/\\s+/g, ' ')), $('#versions-differ').hidden]")
    page.js("go('settings')")
    two = [f"This window {v}", f"The JXL Photo inside it, for Compare and Convert {v}"]
    try:
        assert say({"folder": ""}) == [[], True]          # one version: the line of Programs names it
        assert say({"folder": "D:\\x", "version": "1.2.3", "problem": ""}) == [two + ["Your own JXL Photo folder, for Sync 1.2.3"], False]
        assert say({"folder": "D:\\x", "version": v, "problem": ""})[1] is True
        assert say({"folder": "D:\\x", "version": "", "problem": "tk.mixed"}) == [[], True]
    finally:
        page.js("Today.s = kit; about(); go('photos')")


@browser
def test_what_is_said_of_the_folder(page):
    says = lambda: page.js("$('#work-box').innerText")
    show(page)
    assert "The program's usual place" in says() and "an SSD" in says() and page.js("$('#work-usual')") is None and "Sync" not in says()
    show(page, why="work.gone", chosen="F:\\stick")
    assert "F:\\stick can't be used right now" in says() and "Is its drive plugged in?" in says() and page.js("!!$('#work-usual')")
    show(page, busy=True)
    assert page.js("['pick', 'empty'].map(x => $('#work-' + x).disabled)") == [True, True] and "being made right now" in says()
    show(page, used=0, theirs=7e8, turns=True)
    assert "a hard disk" in says() and "of another window" in says() and page.js("$('#work-empty').disabled")
    show(page, sync={**SYNC, "temp": [{"path": "", "presets": ["A"], "there": False, "free": 0, "drive": ""}]})
    assert "MASTERS and SRGB" in says() and "finished in the library itself" in says() and "the folder above" in says()


@browser
def test_a_refusal_is_said_beside_the_choice(page):
    show(page)
    page.js("window.post_ = post; window.realFetch = fetch; window.fetch = async (u, o) => u === '/api/work' ? new Response(JSON.stringify({error: 'work.photos', detail: 'D:\\\\Photos'}), {status: 400}) : realFetch(u, o)")
    try:
        page.js("Settings.act('pick')")
        page.wait("$('#work-bad')", 10)
        assert page.js("$('#work-bad').textContent").startswith("There are photos in that folder") and "D:\\Photos" in page.js("$('#work-bad').textContent")
        assert page.js("$('#toast').hidden") and page.js("$('#work-pick').disabled") is False
    finally:
        page.js("window.fetch = realFetch; Settings.bad = ''; Settings.load = ask")


@browser
def test_the_quiet_hints_lead_there(page):
    page.js("App.kinds = new Set(['tiff']); Compare.estimates = {}; go('convert')")
    plan = {"task": "masters", "opts": {"d": 0.1, "e": 7}, "out": "D:\\x", "todo": 3, "reading": False, "tiff": None, "need": 0, "drive": "D:", "kinds": {"tiff": 3}, "in_size": 9e8, "free": 1e12,
            "out_exists": False, "unread": 0, "capped": False, "folders": 1, "small": 0, "lossless": None, "exists": [], "exists_n": 0, "clash": [], "clash_n": 0, "notfor": [], "notfor_n": 0, "owners": []}
    w = {"need": 4e9, "free": 1e9, "drive": "C:", "short": False, "slow": None}
    put = lambda **k: page.js(f"Convert.asking = 1e9; Convert.task = 'masters'; Convert.plan = {json.dumps({**plan, 'work': {**w, **k}})}; Convert.panel(); $('#cv-panel').innerText")
    assert "only for a moment" not in put()
    said = put(short=True)
    assert "about 3.7\u00a0GB" in said and "954\u00a0MB are free on drive C." in said
    page.js("$('#work-short .link').click()")
    assert page.js("App.screen + $('#st-nav .on').dataset.to") == "settingswork"
    page.js("go('convert')")
    said = put(slow={"drive": "D:", "better": "E:", "free": 1e11})
    assert "same hard disk (drive D)" in said and "drive E, which is an SSD" in said
    page.js("$('#work-slow .quiet').click()")
    assert page.js("$('#work-slow')") is None
    page.wait("fetch('/api/state', {headers: {'X-Token': TOKEN}}).then(r => r.json()).then(s => s.settings.hints.includes('slow'))", 10)
    page.js("go('photos')")


@browser
@pytest.mark.parametrize("full,lost,said,link", [
    ({"what": "work", "both": False, "drive": "C:", "free": 1}, False, "Drive C ran out of room for the files needed only", True),
    ({"what": "out", "both": True, "drive": "C:", "free": 1}, False, "Drive C is full. Your new photos go there", True),
    ({"what": "out", "both": False, "drive": "D:", "free": 1}, False, "Drive D, where the new photos go, is full", False),
    (None, True, "disappeared during the conversion", True)])
def test_a_run_without_room_leads_to_the_setting(page, full, lost, said, link):
    run = {"state": "done", "total": 2, "done": 2, "proven": 0, "lanes": 1, "asked": 1, "ok": 1, "failed_n": 1, "skipped_n": 0, "kept_n": 0, "active": [], "last": [], "left": None, "spent": 3,
           "in": 5e6, "out": 1e6, "progress": 1, "cancelled": False, "task": "srgb", "folder": "D:\\x", "opts": {}, "need": 1, "failed": [{"id": "no", "name": "a.tif", "folder": "", "why": "No space left on device", "log": "", **({"key": "fail.work"} if lost else {})}],
           "notes": [], "kept": [], "skipped": [], "unfit": [], "exists_n": 0, "full": full, "lost": lost, "unread": 0, "capped": False, "notfor_n": 0, "not_started": 0}
    page.js(f"Convert.run = {json.dumps(run)}; Convert.showSetup = false; go('convert'); Convert.result()")
    text = page.js("$('#cv').innerText")
    assert said in text and "1 photo converted, 1 could not be" in text and page.js("!!$('#run-full .link, #run-lost .link')") is link
    page.js("Convert.run = null; Convert.showSetup = true; go('photos')")


@browser
def test_one_is_said_as_one(page):
    page.js("language('pt')")
    say = lambda n, o: page.js(f"Go.made({{todo: {n}, over: {o}}})")
    assert say(5, 1) == "5 feitos, 1 deles trocou um JXL antigo" and say(5, 2) == "5 feitos, 2 deles trocaram um JXL antigo"
    assert say(1, 1) == "1 feito, que trocou um JXL antigo" and say(3, 0) == "3 feitos"
    assert page.js("Convert.title({failed_n: 1, ok: 1})") == "1 foto convertida, 1 não deu certo"
    page.js("language('en')")
