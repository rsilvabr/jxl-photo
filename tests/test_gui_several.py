"""Several results of one photo side by side (gui/several.py): each picture is what the file is, at the same pixels.

What a picture shows is held, tile by tile, against Compare's own tiles of the same file, for every kind of photo; what is
made for the part in view alone against the encoder's piece; a JPEG's part against the whole JPEG."""

# ruff: noqa: F811
import random
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
tifffile = pytest.importorskip("tifffile")
imagecodecs = pytest.importorskip("imagecodecs")

from test_gui_deeper import WIDE, app, night, picture, post, until, write  # noqa: F401
from test_gui_server import ask, wait_done
from test_gui_tiff import needs

from gui import compare, push, several
from gui import imaging as im

pytestmark = needs
T = 256


@pytest.fixture(autouse=True)
def nothing_beforehand(monkeypatch):
    """Files only where a test asks for them."""
    real = compare.Compare.__init__

    def quiet(self, notify):
        real(self, notify)
        self.prefetch = False
    monkeypatch.setattr(compare.Compare, "__init__", quiet)


def opened(app, *files):
    app.several.notify = app.notify
    app.open_paths([str(f) for f in files])
    wait_done(app.col)
    i = app.col.items[0].id
    post(app, "open", id=i)
    return i, app.compare.photos[i]


def look(app, i, items, view, e=7, whole=False, wait=True, l=0):
    post(app, "several", id=i, e=e, items=items, view=[*view, l], whole=whole)
    if wait:
        s = app.several
        until(lambda: s.quiet and all(s.has(k, how) for k, how in items))


def tiles(app, i, key, how, l, sys_, want, e=7):
    b = post(app, "several_tiles", id=i, key=key, how=how, e=e, l=l, whole=sys_ == "w", tiles=want)
    side = T if sys_ == "w" else T >> l
    n, at, out = len(want), len(want), []
    for k in b[:n]:
        out.append((k, np.frombuffer(b, np.uint8, side * side * 3, at).reshape(side, side, 3)) if k else (0, None))
        at += side * side * 3 if k else 0
    assert at == len(b)
    return out


def made(p, app, d, e=7):
    """The whole file, as Compare makes it for what is looked at."""
    post(app, "want", id=p.id, d=d, e=e)
    r = p.results[(d, e)]
    until(lambda: r.shown is not None or r.state == "error")
    assert r.state != "error", r.error
    return r


def same(app, i, p, key, whole_levels, how="", e=7, views=None):
    """Every tile of the part in view is the whole picture's, on each level."""
    w, h = p.wh
    for l in range(min(3, len(p.shown.levels))):
        for x in range(-(-w // T)):
            for y in range(-(-h // T)):
                k, t = tiles(app, i, key, how, l, "c", [[x, y]], e)[0]
                if not k:
                    continue
                a = whole_levels[l]
                side = T >> l
                part = a[y * side:y * side + side, x * side:x * side + side]
                assert np.array_equal(t[:part.shape[0], :part.shape[1]], part), (key, how, l, x, y)
                yield l, x, y


KINDS = {
    "wide": lambda d: write(d / "a.tif", picture(1, w=1301, h=903)),
    "none": lambda d: write(d / "a.tif", picture(2, w=700, h=500), icc=None),
    "grey": lambda d: write(d / "a.tif", picture(3, w=701, h=501)[..., 0], icc=None),
    "8bit": lambda d: write(d / "a.tif", (picture(4, w=700, h=500) >> 8).astype(np.uint8)),
    "tiny": lambda d: write(d / "a.tif", picture(5, w=90, h=61)),
    **{f"turn{o}": (lambda d, o=o: _turned(d, o)) for o in range(2, 9)},
}


def _turned(d, o):
    f = write(d / "a.tif", picture(6, w=640, h=420))
    with tifffile.TiffFile(f, mode="r+b") as t:
        has = 274 in t.pages[0].tags
        if has:
            t.pages[0].tags[274].overwrite(o)
    if not has:
        tifffile.imwrite(f, picture(6, w=640, h=420), photometric="rgb", extratags=[(274, "H", 1, o, True), (34675, "B", len(WIDE), WIDE, True)])
    return f


@pytest.mark.parametrize("kind", KINDS)
def test_a_picture_is_what_the_file_is(app, tmp_path, kind):
    i, p = opened(app, KINDS[kind](tmp_path))
    if kind.startswith("turn"):
        assert p.px.orientation == int(kind[4:])
    w, h = p.wh
    r = made(p, app, 0.5)
    for how in ("", "e4"):
        look(app, i, [["o", how], ["0.5", how], ["j100", how]], [0, 0, w, h])
        q = im.read_result(r.file, p.px)
        for key, px in (("o", p.px), ("0.5", q)):
            whole = im.Shown(im.to_srgb16(push.pushed(px, how)))
            if not how:
                assert np.array_equal(whole.levels[0], (p.shown if key == "o" else r.shown).levels[0])
            assert len(list(same(app, i, p, key, whole.levels, how))) >= 1
        jpeg = np.asarray(imagecodecs.jpeg8_decode(imagecodecs.jpeg8_encode(p.shown.levels[0], level=100, subsampling="444")))
        whole = im.Shown(im.to_srgb16(push.pushed(im.Pixels(jpeg, None), how)))
        assert len(list(same(app, i, p, "j100", whole.levels, how))) >= 1
    assert {app.several.cuts[k].kind for k in app.several.cuts} == {2}


def test_every_place_of_the_view_is_there(app, tmp_path):
    """Whatever the view, on any level: no hole in it, up to the last odd row."""
    i, p = opened(app, write(tmp_path / "a.tif", picture(1, w=2701, h=1803)))
    w, h = p.wh
    r = random.Random(3)
    for n in range(12):
        l = r.choice((0, 0, 1, 2))
        pw, ph = r.randint(150, 700) << l, r.randint(150, 500) << l
        x, y = r.uniform(0, max(0, w - pw)), r.uniform(0, max(0, h - ph))
        view = [x, y, min(w, x + pw), min(h, y + ph)]
        look(app, i, [["o", ""], ["2", ""]], view, l=l)
        want = [[a, b] for b in range(int(view[1] // T), int(-(-view[3] // T))) for a in range(int(view[0] // T), int(-(-view[2] // T)))]
        for key in ("o", "2"):
            got = tiles(app, i, key, "", l, "c", want)
            assert all(k for k, _ in got), (n, key, l, view)
        got = tiles(app, i, "o", "", l, "c", want)
        for (a, b), (_, t) in zip(want, got):
            side = T >> l
            part = p.shown.levels[l][b * side:(b + 1) * side, a * side:(a + 1) * side]
            assert np.array_equal(t[:part.shape[0], :part.shape[1]], part)


def test_before_there_is_a_file_the_part_is_the_encoders_own(app, tmp_path):
    i, p = opened(app, write(tmp_path / "a.tif", picture(1, w=1500, h=1100)))
    look(app, i, [["o", ""], ["1", ""]], [400, 300, 700, 600])
    c = app.several.cuts["1", 7]
    assert c.kind == 1 and not p.results.get((1.0, 7))                    # and no file was made for it
    x0, y0 = c.rect[:2]
    a, _, _, icc = app.compare.encode_piece(p, c.rect, 1.0, 7, [None], 4)
    assert np.array_equal(c.px.a, a) and c.px.icc == icc and not (x0 % T or y0 % T)
    # The file takes its place, when it is there.
    r = made(p, app, 1.0)
    look(app, i, [["o", ""], ["1", ""]], [400, 300, 700, 600])
    until(lambda: app.several.cuts["1", 7].kind == 2)
    got = tiles(app, i, "1", "", 0, "c", [[2, 1]])[0]
    assert got[0] == 2 and np.array_equal(got[1], r.shown.levels[0][256:512, 512:768])


def test_far_out_only_the_whole_file_is_shown(app, tmp_path):
    i, p = opened(app, write(tmp_path / "a.tif", picture(1, w=2601, h=1803)))
    w, h = p.wh
    post(app, "several", id=i, e=7, items=[["o", "e"], ["1", "e"], ["j100", "e"]], view=[0, 0, w, h, 2], whole=True)
    s = app.several
    until(lambda: s.quiet and s.has("o", "e") and s.has("j100", "e"))
    assert not s.has("1", "e") and tiles(app, i, "1", "e", 2, "w", [[0, 0]])[0][0] == 0      # (never a piece in place of the whole)
    r = made(p, app, 1.0)
    look(app, i, [["o", "e"], ["1", "e"]], [0, 0, w, h], whole=True, l=2)
    whole = im.Shown(im.to_srgb16(push.pushed(im.read_result(r.file, p.px), "e")))
    for l in (2, 3):
        for x in range(-(-w >> l) // T + 1):
            k, t = tiles(app, i, "1", "e", l, "w", [[x, 0]])[0]
            if k:
                assert t.tobytes() == whole.tile(l, x, 0)
    assert s.cuts["1", 7].nbytes < w * h                                  # only what the zoom needs stays


@pytest.mark.parametrize("kind", ["jpeg", "packed", "lossy", "lossless"])
def test_a_photo_that_is_no_tiff(app, tmp_path, kind):
    import subprocess

    from PIL import Image

    from gui import paths
    Image.fromarray((picture(7, w=700, h=500) >> 8).astype(np.uint8)).save(tmp_path / "a.png" if kind.startswith("loss") else tmp_path / "a.jpg", **({} if kind.startswith("loss") else {"quality": 92}))
    f = tmp_path / ("a.png" if kind.startswith("loss") else "a.jpg")
    if kind != "jpeg":
        out = tmp_path / "in" / "a.jxl"
        out.parent.mkdir()
        assert not subprocess.run([paths.tool("cjxl"), str(f), str(out), "-d", "1" if kind == "lossy" else "0"], capture_output=True, check=False).returncode
        f = out
    i, p = opened(app, f)
    look(app, i, [["o", ""], ["2", ""]], [0, 0, 700, 500])                # a part first
    until(lambda: app.several.has("2", ""))
    r = made(p, app, 2.0)
    for how in ("", "es"):
        look(app, i, [["o", how], ["2", how]], [0, 0, 700, 500])
        until(lambda: app.several.cuts["2", 7].kind == 2)
        q = im.read_jxl(r.file)
        for key, px in (("o", p.px), ("2", q)):
            whole = im.Shown(im.to_srgb16(push.pushed(px, how)))
            assert list(same(app, i, p, key, whole.levels, how))


def test_the_small_copy_is_held_against_itself(app, tmp_path):
    app.open_paths([str(write(tmp_path / "a.tif", picture(1, w=1500, h=1100)))])
    wait_done(app.col)
    q = post(app, "open", id=app.col.items[0].id, copy={"long": 800, "sharpen": "screen"})
    p = app.compare.photos[q["id"]]
    r = made(p, app, 1.0)
    look(app, q["id"], [["o", ""], ["1", ""]], [0, 0, *p.wh])
    until(lambda: app.several.cuts["1", 7].kind == 2)
    assert list(same(app, q["id"], p, "1", r.shown.levels)) and list(same(app, q["id"], p, "o", p.shown.levels))


# --- never the wrong picture ------------------------------------------------------------------

def test_nothing_of_another_photo_or_effort(app, tmp_path):
    a, b = write(tmp_path / "a.tif", picture(1, w=900, h=700)), write(tmp_path / "b.tif", picture(9, light=0.2, w=900, h=700))
    app.open_paths([str(a), str(b)])
    wait_done(app.col)
    one, two = (x.id for x in app.col.items)
    post(app, "open", id=one)
    look(app, one, [["o", ""], ["1", ""]], [0, 0, 300, 300])
    assert tiles(app, one, "1", "", 0, "c", [[0, 0]])[0][0]
    assert not tiles(app, one, "1", "", 0, "c", [[0, 0]], e=5)[0][0]      # another effort is another file
    assert not tiles(app, one, "1", "e", 0, "c", [[0, 0]])[0][0]          # another push is another picture
    assert not tiles(app, one, "1", "", 0, "c", [[3, 2]])[0][0]           # another place
    post(app, "open", id=two)
    assert not app.several.cuts                                           # with the photo its pictures go
    assert ask(app, "POST", "/api/several_tiles", {"id": two, "key": "1", "how": "", "e": 7, "l": 0, "tiles": [[0, 0]]})[1] == b"\0"
    look(app, two, [["o", ""], ["1", ""]], [0, 0, 300, 300])
    assert not tiles(app, one, "1", "", 0, "c", [[0, 0]])[0][0]           # asked late for the first one


def test_what_comes_too_late_is_thrown_away(app, tmp_path, monkeypatch):
    """The photo is left while a picture is being made: nothing of it arrives in the next one."""
    a, b = write(tmp_path / "a.tif", picture(1, w=900, h=700)), write(tmp_path / "b.tif", picture(9, light=0.2, w=900, h=700))
    app.open_paths([str(a), str(b)])
    wait_done(app.col)
    one, two = (x.id for x in app.col.items)
    post(app, "open", id=one)
    real, go, began = app.compare.encode_piece, threading.Event(), threading.Event()

    def slow(p, *k):
        if p.id == one:
            began.set()
            go.wait(20)
        return real(p, *k)
    monkeypatch.setattr(app.compare, "encode_piece", slow)
    look(app, one, [["1", ""]], [0, 0, 300, 300], wait=False)
    assert began.wait(20)
    post(app, "open", id=two)
    look(app, two, [["o", ""]], [0, 0, 300, 300])
    go.set()
    until(lambda: app.several.quiet)
    assert set(app.several.cuts) == {("o", 0)} and app.several.at.p.id == two


def test_a_view_asked_for_again_stops_nothing(app, tmp_path, monkeypatch):
    i, _ = opened(app, write(tmp_path / "a.tif", picture(1, w=900, h=700)))
    real, n = app.compare.encode_piece, []

    def counted(*k):
        n.append(k[2])
        time.sleep(0.2)
        return real(*k)
    monkeypatch.setattr(app.compare, "encode_piece", counted)
    items = [["o", ""], ["0.5", ""], ["1", ""], ["2", ""]]
    for x in (0, 3, 5, 8):                                                # a drag of some pixels
        look(app, i, items, [x, 0, x + 300, 300], wait=False)
        time.sleep(0.05)
    look(app, i, items, [8, 0, 308, 300])
    assert sorted(n) == [0.5, 1.0, 2.0]


def test_leaving_ends_all_of_it(app, tmp_path):
    i, _ = opened(app, write(tmp_path / "a.tif", picture(1, w=3000, h=2200, noise=4000)))
    look(app, i, [["o", ""], *([str(d), ""] for d in (0.05, 0.1, 0.2, 0.5, 1, 2))], [0, 0, 2000, 2000], e=9, wait=False)
    until(lambda: app.several.running, 20)
    post(app, "several", do="rest", id=i)
    until(lambda: app.several.quiet, 20)
    assert not app.several.cuts and app.several.at is None


def test_two_hundred_presses(app, tmp_path):
    """Places, pushes, distances, efforts and stops in any order: at the end stands what was asked for last, and it is right."""
    i, p = opened(app, write(tmp_path / "a.tif", night(1120, 800)))
    r = random.Random(11)
    files = {d: made(p, app, d) for d in (1.0, 2.0)}
    for n in range(200):
        x, y, how = r.uniform(0, 700), r.uniform(0, 500), r.choice(("", "e", "e4", "s", "e6s"))
        items = [["o", ""], ["o", how], *([str(d), how] for d in r.sample(("0.5", "1", "2", "5", "0.3"), 3)), ["j95", how]]
        if r.random() < 0.08:
            post(app, "several", do="rest", id=i)
        else:
            look(app, i, items, [x, y, x + 280, y + 240], e=r.choice((3, 7)), wait=False)
        if r.random() < 0.3:
            time.sleep(r.random() * 0.1)
    look(app, i, [["o", "e4"], ["1", "e4"], ["2", "e4"], ["j95", "e4"]], [300, 200, 600, 460])
    until(lambda: all(app.several.cuts[k, 7].kind == 2 for k in ("1", "2")))
    for key, px in [("o", p.px), *((f"{d:g}", im.read_result(f.file, p.px)) for d, f in files.items())]:
        assert list(same(app, i, p, key, im.Shown(im.to_srgb16(push.pushed(px, "e4"))).levels, "e4"))
    assert len(app.several.cuts) <= several.PICTURES + 2 and not [e for e in app.said if e["t"] == "several" and e.get("error")]


def test_only_what_the_page_may_ask_for(app, tmp_path):
    i, _ = opened(app, write(tmp_path / "a.tif", picture(1, w=400, h=300)))
    for bad in ({"items": [["o", "e5"]]}, {"items": [["j7", ""]]}, {"items": [["x", ""]]}, {"items": [["1", ""]] * 40}, {"items": "o"}, {"view": [0, 0, 9e9, 1, 0]}, {"view": [5, 5, 5, 5, 0]}):
        assert ask(app, "POST", "/api/several", {"id": i, "e": 7, "items": [["o", ""]], "view": [0, 0, 300, 300, 0], **bad})[0] == 400, bad
    assert ask(app, "POST", "/api/several", {"id": "c9-9", "e": 7, "items": [["o", ""]], "view": [0, 0, 300, 300, 0]})[0] in (404, 409)


def test_a_distance_that_is_no_step_gets_its_size_too(app, tmp_path):
    """0.2 is no step of the list: its file and its estimate are made because the grid shows it, and only as long as it does."""
    i, p = opened(app, write(tmp_path / "a.tif", picture(1, w=900, h=700)))
    assert p.more == () and 0.2 not in app.compare._to_guess(p, 7)
    look(app, i, [["o", ""], ["0.2", ""], ["1", ""]], [0, 0, 300, 300])
    assert p.more == (0.2,) and 0.2 in app.compare._to_guess(p, 7)
    app.compare.prefetch, app.compare.choice = True, "always"
    post(app, "want", id=i, d=1, e=7)
    until(lambda: p.results.get((0.2, 7)) and p.results[0.2, 7].size)
    post(app, "several", do="rest", id=i)
    assert p.more == ()


def test_the_size_of_the_jpeg_is_the_whole_ones(app, tmp_path):
    i, p = opened(app, write(tmp_path / "a.tif", picture(1, w=900, h=700)))
    look(app, i, [["o", ""], ["j100", ""], ["j95", ""]], [0, 0, 300, 300])
    until(lambda: len([e for e in app.said if e["t"] == "several" and e.get("size")]) >= 2)
    says = {e["key"]: e["size"] for e in app.said if e["t"] == "several" and e.get("size")}
    for q in (100, 95):
        assert says[f"j{q}"] == len(imagecodecs.jpeg8_encode(p.shown.levels[0], level=q, subsampling="444"))


def test_a_place_that_is_not_all_white(app, tmp_path):
    """Where a photo has no dark place with detail, the grid must not end where the push leaves only white."""
    a = picture(1, light=0.75, noise=300, w=1600, h=1200)
    a[:, :500] //= 40
    i, _ = opened(app, write(tmp_path / "a.tif", a))
    white, dark = [1200, 600], [250, 600]
    assert post(app, "several_place", id=i, how="e4", places=[white, dark]) == {"places": [dark]}
    assert post(app, "several_place", id=i, how="e4", places=[white]) == {"places": []}
    assert post(app, "several_place", id=i, how="", places=[white]) == {"places": [white]}


def test_in_a_blind_round_nothing_is_replaced(app, tmp_path):
    i, p = opened(app, write(tmp_path / "a.tif", picture(1, w=900, h=700)))
    ask_ = lambda still: post(app, "several", id=i, e=7, items=[["o", ""], ["1", ""]], view=[0, 0, 300, 300, 0], whole=False, still=still)
    look(app, i, [["o", ""], ["1", ""]], [0, 0, 300, 300])
    made(p, app, 1.0)
    ask_(True)
    time.sleep(0.3)
    until(lambda: app.several.quiet)
    assert app.several.cuts["1", 7].kind == 1
    ask_(False)
    until(lambda: app.several.cuts["1", 7].kind == 2)


def test_the_set_that_is_remembered():
    c = several.clean_sets
    assert c(None) == c([]) == c({"x": [1]}) == {}
    assert c({"master": [2, 0.1, 0.1, 0, -1, 99, True, None, "j95", "j100", "j7", "o"], "jpeg": [1, "j100"], "lost": "1"}) == {"master": [0.1, 2, "j100", "j95"], "jpeg": [1]}
    assert len(c({"copy": [n / 10 for n in range(1, 40)] + ["j100"]})["copy"]) == several.PICTURES


# --- the whole photo, far out: by the memory that is free

def out_far(app, i, p, files, how="e4", still=False):
    w, h = p.wh
    post(app, "several", id=i, e=7, items=[["o", ""], ["o", how], *([f"{d:g}", how] for d in files), ["j100", how]], view=[0, 0, w, h, 2], whole=True, still=still)


@pytest.mark.parametrize("turn", [1, 6, 3])
def test_far_out_each_is_the_whole_ones_reduced(app, tmp_path, turn):
    """Read and made smaller strip by strip: not one pixel other than made as a whole. Odd sides, turned, and a level that is left out."""
    f = write(tmp_path / "a.tif", picture(1, w=2701, h=1803))
    tifffile.imwrite(f, picture(1, w=2701, h=1803), photometric="rgb", extratags=[(274, "H", 1, turn, True), (34675, "B", len(WIDE), WIDE, True)])
    i, p = opened(app, f)
    assert p.px.orientation == turn
    r = made(p, app, 1.0)
    out_far(app, i, p, (1.0,))
    until(lambda: app.several.quiet and app.several.has("1", "e4"))
    for key, px in (("1", im.read_result(r.file, p.px)), ("o", p.px)):
        whole = im.Shown(im.to_srgb16(push.pushed(px, "e4")))
        c = app.several.cuts[key, 7 if key == "1" else 0]
        assert c.shown["e4"].levels[:2] == [None, None] and len(c.shown["e4"].levels) == len(whole.levels)
        for a, b in zip(c.shown["e4"].levels[2:], whole.levels[2:]):
            assert np.array_equal(a, b), key
        assert tiles(app, i, key, "e4", 2, "w", [[0, 0]])[0][1].tobytes() == whole.tile(2, 0, 0)


@pytest.mark.parametrize("free,most", [(40, 4), (5, 2), (2.5, 1)])
def test_so_many_files_are_read_as_the_memory_holds(app, tmp_path, monkeypatch, free, most):
    """free: so many times what one takes. What is being read counts, also before it has taken its room."""
    i, p = opened(app, write(tmp_path / "a.tif", picture(1, w=1301, h=903)))
    files = (0.5, 1.0, 2.0, 5.0)
    for d in files:
        made(p, app, d)
    s, now, peak, lock = app.several, [0], [0], threading.Lock()
    monkeypatch.setattr(s, "_free", lambda: free * s._each(p))
    monkeypatch.setattr(several, "ABREAST", 1 << 40)
    real = s._source

    def slow(*a):
        with lock:
            now[0] += 1
            peak[0] = max(peak[0], now[0])
        time.sleep(0.15)
        try:
            return real(*a)
        finally:
            with lock:
                now[0] -= 1
    monkeypatch.setattr(s, "_source", slow)
    out_far(app, i, p, files)
    until(lambda: s.quiet and all(s.has(f"{d:g}", "e4") for d in files))
    assert peak[0] == most


def test_no_more_than_so_much_at_once(app, tmp_path):
    """However much is free: 45 megapixels three at a time, 100 one after the other."""
    s = app.several

    class P:
        kind = "tiff"

        def __init__(self, mp):
            self.wh = (mp * 1000, 1000)
    at = several.Look(P(45), 7, None, 2)
    s._free = lambda: 1 << 40
    fits = lambda at: next(n for n in range(9) if not s._room(at, n))
    assert fits(at) == 3 and fits(several.Look(P(100), 7, None, 3)) == 1 and fits(several.Look(P(10), 7, None, 0)) == 4
    app.compare._paused = True
    assert fits(at) == 1


def test_when_not_even_one_fits_it_is_said(app, tmp_path, monkeypatch):
    i, p = opened(app, write(tmp_path / "a.tif", picture(1, w=1301, h=903)))
    made(p, app, 1.0)
    made(p, app, 2.0)
    s, room = app.several, [0.5]
    monkeypatch.setattr(s, "_free", lambda: room[0] * s._each(p))
    monkeypatch.setattr(s, "_source", lambda *a: pytest.fail("it was tried all the same") if room[0] < 2 else several.Several._source(*a))
    app.said.clear()
    out_far(app, i, p, (1.0, 2.0))
    until(lambda: s.quiet)
    short = {e["key"] for e in app.said if e["t"] == "several" and e.get("short")}
    assert short == {"1", "2", "j100"} and s.has("o", "e4") and not s.has("1", "e4")
    # Near, a part is made by the encoder instead: that takes little.
    look(app, i, [["o", ""], ["1", ""]], [0, 0, 300, 300])
    assert s.cuts["1", 7].kind == 1
    room[0] = 20                                                           # there is room again
    out_far(app, i, p, (1.0, 2.0))
    until(lambda: s.quiet and s.has("1", "e4") and s.has("2", "e4") and s.has("j100", "e4"))


def test_the_free_memory_is_the_programs_own_measure(app, monkeypatch):
    from gui import fits, pace
    s = app.several
    monkeypatch.setattr(compare, "free_memory", lambda: 5 << 30)
    monkeypatch.setattr(fits, "free", lambda: (9 << 30, 8 << 30))
    assert s._free() == 5 << 30
    monkeypatch.setattr(fits, "free", lambda: (2 << 30, 8 << 30))          # (RAM and paging file: promised to others)
    assert s._free() == 2 << 30
    monkeypatch.setitem(pace.chosen, "limit", False)                       # Settings: the memory is no limit
    assert s._free() > 1 << 50
