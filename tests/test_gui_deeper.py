"""Looking deeper: the hardest places of a folder, the push, the small copy in
Compare and the blind test (gui/sheet.py, choose.py, push.py)."""
import io
import json
import os
import struct
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
tifffile = pytest.importorskip("tifffile")
imagecodecs = pytest.importorskip("imagecodecs")

from gui import choose, compare, convert, engine, imaging, measure, paths, push, server, sheet, shell  # noqa: E402
from test_gui_server import ask, wait_done  # noqa: E402

WIDE = imagecodecs.cms_profile("rgb", whitepoint=[0.3457, 0.3585], gamma=2.2,
                               primaries=[0.7347, 0.2653, 0.1596, 0.8404, 0.0366, 0.0001])


def picture(seed, light=0.5, noise=600, w=900, h=700):
    r = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w]
    base = 65535 * light * (0.75 + 0.25 * np.sin(x / 90 + seed) * np.cos(y / 70))
    a = base[..., None] * np.array([1.0, 0.9, 0.8]) + r.normal(0, noise, (h, w, 3))
    return np.clip(a, 0, 65535).astype(np.uint16)


def write(path, a, iso=0, model="", icc=WIDE):
    """A TIFF with the camera's notes, as a raw converter writes it."""
    from PIL import Image
    tags = [(34675, "B", len(icc), icc, True)] if icc else []
    if model:
        tags += [(271, "s", 0, "NIKON CORPORATION", True), (272, "s", 0, model, True)]
    tifffile.imwrite(path, a, photometric="rgb" if a.ndim == 3 else "minisblack", extratags=tags, software="Capture One")
    if iso:                                              # an EXIF folder at the end of the file, and a tag that points to it
        with tifffile.TiffFile(path) as t:
            p = t.pages[0]
            at = p.offset
        data = bytearray(path.read_bytes())
        n = struct.unpack("<H", data[at:at + 2])[0]
        entries = [bytes(data[at + 2 + i * 12:at + 14 + i * 12]) for i in range(n)]
        while len(data) % 2:
            data += b"\0"
        exif = len(data)
        data += struct.pack("<HHHIHHI", 1, 34855, 3, 1, iso, 0, 0)
        entries = sorted(entries + [struct.pack("<HHII", 34665, 4, 1, exif)], key=lambda e: struct.unpack("<H", e[:2])[0])
        new = len(data)
        data += struct.pack("<H", n + 1) + b"".join(entries) + b"\0\0\0\0"
        data[4:8] = struct.pack("<I", new)
        path.write_bytes(data)
    return path


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    a = server.App(shell.NoShell())
    s, _ = server.serve(a)
    a.port = s.server_address[1]
    a.said = []
    tell = a.notify
    a.notify = lambda ev: (a.said.append(ev), tell(ev))
    a.compare.notify = a.sheet.notify = a.notify
    yield a
    s.shutdown()
    a.close()


def post(app, path, **b):
    st, r = ask(app, "POST", "/api/" + path, b)
    assert st == 200, r
    return json.loads(r) if r[:1] == b"{" else r


def until(what, seconds=90):
    end = time.time() + seconds
    while not (r := what()):
        assert time.time() < end
        time.sleep(0.02)
    return r


# --- the push ----------------------------------------------------------------------------

@pytest.mark.parametrize("how", push.KINDS[1:])
def test_the_push_never_turns_two_lights_around(how):
    y = push.curve(np.linspace(0, 1, 65536), how)
    assert (np.diff(y) >= 0).all() and y[0] == 0 and abs(y[-1] - 1) < 1e-9
    assert push.curve(np.array([0.001]), "s")[0] > 0.007                    # nearly three stops in the deep shadow
    assert push.curve(np.array([0.5]), "s")[0] < 0.54                       # and next to nothing in the light
    if not how.endswith("s"):                                               # (with the shadows it is lifted from where it is then)
        assert push.curve(np.array([0.0001]), how)[0] / 0.0001 == pytest.approx({"e": 4, "e4": 16, "e6": 64}[how])


def night(w=1600, h=1200, seed=5):
    """Dark with fine detail on the left, bright on the right, and a black corner without anything."""
    r = np.random.default_rng(seed)
    a = r.normal(size=(h, w))
    a = (a + np.roll(a, 1, 0) + np.roll(a, 1, 1) + np.roll(a, 1, (0, 1))) / 2 + np.kron(r.normal(size=(h // 40, w // 40)), np.ones((40, 40)))
    light = np.where(np.arange(w) < w * 0.6, 0.0025, 0.35) * np.exp(0.35 * a)
    light[: h // 3, : w // 4] = 0
    return np.round(np.clip(light, 0, 1)[..., None] ** (1 / 2.2) * np.array([1, 0.97, 0.95]) * 65535).astype(np.uint16)


def test_a_hard_place_is_dark_and_has_detail(app, tmp_path):
    """After a push the loss shows elsewhere than in the verdict: in the dark, where there is something to lose. Nothing of it is in the
    verdict, and a photo without such a place has none."""
    write(tmp_path / "night.tif", night())
    write(tmp_path / "day.tif", picture(1, light=0.7, noise=300, w=1600, h=1200))
    write(tmp_path / "tiny.tif", picture(1, light=0.01, w=200, h=150))
    app.open_paths([str(tmp_path / f"{n}.tif") for n in ("night", "day", "tiny")])
    wait_done(app.col)
    ids = {i.name[:-4]: i.id for i in app.col.items}
    post(app, "open", id=ids["night"])
    before = {}
    for how in ("e4", "e6", "e4s"):
        at = post(app, "hard", id=ids["night"], how=how)["places"]
        assert 0 < len(at) <= 12 and all(x < 1600 * 0.6 + 64 and not (x < 1600 // 4 - 128 and y < 1200 // 3 - 128) for x, y in at), (how, at)
        before[how] = at
    p = app.compare.photos[ids["night"]]
    assert post(app, "hard", id=ids["night"], how="e4")["places"] == before["e4"] and set(p.hard) == set(before)      # looked for once
    assert not p.results                                                    # (it is no result, and nothing hangs on it)
    s, real = p.s16, compare.places.hardest(p.s16, p.px, lambda r, h: app.compare.encode_part(p, r, 1.0, 7, h), "e4")
    assert [q[2] for q in real] == sorted(q[2] for q in real) and [q[:2] for q in real] == before["e4"] and s.dtype == np.uint16
    for n in ("day", "tiny"):
        post(app, "open", id=ids[n])
        assert post(app, "hard", id=ids[n], how="e4") == {"places": []}
    for how in ("", "e5", "n"):
        assert ask(app, "POST", "/api/hard", {"id": ids["tiny"], "how": how})[0] == 400


def test_the_quick_part_goes_the_way_of_the_file(app, tmp_path):
    """Near black, after four and six stops: a part made at once is no better and no worse than the whole file Convert writes, by the
    same score. It is made in the photo's own colours, never in the screen's."""
    write(tmp_path / "night.tif", night())
    app.open_paths([str(tmp_path / "night.tif")])
    wait_done(app.col)
    i = app.col.items[0].id
    post(app, "open", id=i)
    post(app, "want", id=i, d=0.3, e=7)
    p = app.compare.photos[i]
    r = p.results[(0.3, 7)]
    until(lambda: r.shown is not None and r.file)
    whole, rect = imaging.read_result(r.file, p.px), (320, 560, 832, 1072)
    part = app.compare.encode_part(p, rect, 0.3, 7, [None])
    assert part.icc == p.px.icc == WIDE
    cut = lambda px: imaging.Pixels(np.ascontiguousarray(px.a[rect[1]:rect[3], rect[0]:rect[2]]), px.icc)
    for how in ("", "e4", "e6"):
        o, a, b = (imaging.to_srgb16(push.pushed(x, how)) for x in (cut(p.px), cut(whole), part))
        assert abs(measure.score(o, a, [None]) - measure.score(o, b, [None])) < 3, how


def test_a_look_for_a_hard_place_ends_with_the_photo(app, tmp_path, monkeypatch):
    write(tmp_path / "night.tif", night())
    write(tmp_path / "other.tif", picture(2))
    app.open_paths([str(tmp_path / f"{n}.tif") for n in ("night", "other")])
    wait_done(app.col)
    ids = {i.name[:-4]: i.id for i in app.col.items}
    post(app, "open", id=ids["night"])
    began, real, got = threading.Event(), app.compare.encode_part, []

    def slow(*a):
        began.set()
        time.sleep(0.4)
        return real(*a)
    monkeypatch.setattr(app.compare, "encode_part", slow)
    t = threading.Thread(target=lambda: got.append(ask(app, "POST", "/api/hard", {"id": ids["night"], "how": "e6"})))
    t.start()
    assert began.wait(30)
    post(app, "open", id=ids["other"])
    t.join(30)
    assert not t.is_alive() and got[0][0] == 409 and "err.overtaken" in str(got[0][1])


def test_two_stops_are_four_times_the_light_whatever_the_profile():
    a = picture(1, light=0.3, noise=0)
    linear = imagecodecs.cms_profile("rgb", whitepoint=[0.3457, 0.3585], gamma=1.0,
                                     primaries=[0.7347, 0.2653, 0.1596, 0.8404, 0.0366, 0.0001])
    light = lambda px: imagecodecs.cms_transform(px.a, px.icc, linear, outdtype=np.float32, intent=1)
    for icc in (WIDE, imagecodecs.cms_profile("srgb"), imagecodecs.cms_profile("adobergb")):
        px = imaging.Pixels(a, icc)
        before, after = light(px), light(push.pushed(px, "e"))
        assert after.max() < 1 and np.abs(after / before - 4).max() < 0.02


def test_the_push_shows_what_the_screen_cannot():
    """Two pictures less than one step of the screen apart look the same; made
    from the 16-bit pixels, the push tells them apart. From the screen's own
    pixels it never could."""
    a = np.full((64, 64, 3), 9000, np.uint16)
    b = a + np.uint16(60)
    show = lambda x, how: imaging.to8(imaging.to_srgb16(push.pushed(imaging.Pixels(x, WIDE), how)))
    assert np.array_equal(show(a, ""), show(b, ""))
    assert not np.array_equal(show(a, "es"), show(b, "es"))


def test_a_push_for_every_kind_of_photo():
    grey = np.linspace(0, 20000, 64 * 64).astype(np.uint16).reshape(64, 64)
    for a, icc in ((grey, None), (grey, grey_icc(2.2)), (grey, WIDE), ((grey >> 8).astype(np.uint8), None),
                   (np.stack([grey] * 3, -1), None)):
        px = imaging.Pixels(np.ascontiguousarray(a), icc)
        q = push.pushed(px, "e")
        assert q.a.dtype == np.uint16 and q.a.shape[:2] == a.shape[:2]
        assert q.a.mean() > a.mean() * 1.3 and push.pushed(px, "") is px
    assert push._luts(None, "e")[0] is push._luts(None, "e")[2]


# --- choosing --------------------------------------------------------------------------------

class Item:
    def __init__(self, n, folder="", treat="", kind="tiff"):
        self.id, self.path, self.rel, self.treat, self.kind = f"i{n}", str(n), folder, treat, kind


def facts(iso=100, light=0.45, detail=1.5, colour=0.1, camera="Z 8", scan=False):
    return dict(iso=iso, light=light, detail=detail, colour=colour, camera=camera, scan=scan, folder="")


def test_the_ends_of_the_folder_are_among_the_twelve():
    pool = [(Item(n), facts(iso=100 + n, light=0.4 + n / 1000)) for n in range(40)]
    odd = {"iso": facts(iso=12800), "dark": facts(light=0.05), "bright": facts(light=0.92), "smooth": facts(detail=-1.5),
           "fine": facts(detail=4.0), "scan": facts(iso=0, camera="", scan=True)}
    pool += [(Item(w), f) for w, f in odd.items()] + [(Item("other"), facts(camera="Z f"))]
    got = {i.path: f["why"] for i, f in choose.pick(pool)}
    assert len(got) == 12 and "other" in got
    assert {w: got.get(w) for w in odd} == {w: w for w in odd}


def test_a_burst_is_not_twelve_photos():
    """The frames beside the darkest one are as dark: one of them is enough."""
    pool = [(Item(f"night{n}"), facts(iso=6400 + n, light=0.05 + n / 1e4, detail=3.5)) for n in range(20)]
    pool += [(Item(f"day{n}"), facts(iso=64 * (n + 1), light=0.3 + n / 20, detail=n / 4, colour=n / 20)) for n in range(11)]
    got = [i.path for i, _ in choose.pick(pool)]
    assert sum(p.startswith("night") for p in got) == 1


def test_what_the_camera_noted(tmp_path):
    f = write(tmp_path / "a.tif", picture(1), 6400, "NIKON Z 8")
    assert choose.noted(f, "tiff") == {"iso": 6400, "camera": "NIKON Z 8"[6:]}
    g = write(tmp_path / "b.tif", picture(1))
    assert choose.noted(g, "tiff") == {"iso": 0, "camera": ""}
    (tmp_path / "c.tif").write_bytes(b"II*\0 broken")
    assert choose.noted(tmp_path / "c.tif", "tiff") == {"iso": 0, "camera": ""}
    from PIL import Image
    ex = Image.Exif()
    ex[271], ex[272] = "Canon", "Canon EOS R5"
    ex.get_ifd(0x8769)[34855] = 800
    Image.new("RGB", (16, 16)).save(tmp_path / "d.jpg", exif=ex)
    assert choose.noted(tmp_path / "d.jpg", "jpeg") == {"iso": 800, "camera": "EOS R5"}
    data = ex.tobytes()[6:]
    box = lambda n, d: struct.pack(">I", len(d) + 8) + n + d
    for name, body in ((b"Exif", b"\0\0\0\0" + data), (b"brob", b"Exif" + imagecodecs.brotli_encode(b"\0\0\0\0" + data))):
        (tmp_path / "e.jxl").write_bytes(b"\0\0\0\x0cJXL \r\n\x87\n" + box(b"ftyp", b"jxl \0\0\0\0jxl ") + box(name, body))
        assert choose.noted(tmp_path / "e.jxl", "jxl") == {"iso": 800, "camera": "EOS R5"}


@pytest.mark.parametrize("how", [{}, {"compression": "deflate", "rowsperstrip": 64}, {"compression": "deflate", "rowsperstrip": 5},
                                 {"tile": (64, 64)}, {"compression": "lzw", "rowsperstrip": 700}])
def test_a_look_is_the_same_however_the_tiff_is_stored(tmp_path, how):
    a = picture(3, light=0.2, noise=900)
    tifffile.imwrite(tmp_path / "a.tif", a, photometric="rgb", **how)
    got = choose.look(tmp_path / "a.tif", "tiff")
    s = a.astype(np.float32).mean(2) / 65535
    assert abs(got["light"] - np.median(s)) < 0.03
    assert abs(got["detail"] - np.log2(np.abs(np.diff(s)).mean() * 255 + 0.1)) < 0.4


# --- the sheet ----------------------------------------------------------------------------------

@pytest.fixture
def folder(tmp_path):
    d = tmp_path / "Kyoto [final]"
    d.mkdir()
    for n in range(15):
        write(d / f"p{n:02}.tif", picture(n, 0.15 + n / 20, 200 + 150 * n, 640 + 8 * n, 560), 64 * 2 ** (n % 8),
              ("NIKON Z 8", "NIKON Z f")[n % 2])
    (d / "broken.tif").write_bytes((d / "p00.tif").read_bytes()[:9000])
    return d


def ready(app, d):
    return until(lambda: (s := app.sheet.public())["state"] == "ready" and s["d"] == d and
                 all(t["spot"] or t["error"] for t in s["tiles"]) and s)


def test_the_sheet_from_beginning_to_end(app, folder):
    before = {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in folder.iterdir()}
    app.open_paths([str(folder)])
    s = post(app, "sheet", d=2, e=3, kinds=["tiff"])
    assert s["state"] == "choosing"
    s = ready(app, 2.0)
    assert len(s["tiles"]) == 12 and s["left"] <= 3 and not [t for t in s["tiles"] if t["error"]]
    assert "broken.tif" not in [t["name"] for t in s["tiles"]]
    assert {t["iso"] for t in s["tiles"]} >= {64, 8192} and {t["camera"] for t in s["tiles"]} == {"Z 8", "Z f"}
    partial = [ev for ev in app.said if ev["t"] == "sheet" and 0 < sum(bool(t["spot"]) for t in ev["tiles"]) < 12]
    assert partial                                                        # they arrive one by one

    # a place: both sides, pixel for pixel, from the photo itself
    t = s["tiles"][0]
    b = post(app, "picture", id=t["id"], d=2, e=3, w=200, h=120)
    w, h = struct.unpack("<HH", b[:4])
    o, r = np.frombuffer(b[4:], np.uint8).reshape(2, h, w, 4)
    assert (w, h) == (200, 120) and not np.array_equal(o, r) and (o[..., 3] == 255).all()
    px = imaging.read_tiff(folder / t["name"])
    shown = imaging.to8(imaging.to_srgb16(px))
    x, y = t["spot"]["x"] - 100, t["spot"]["y"] - 60
    H, W = shown.shape[:2]
    x, y = max(0, min(x, W - 200)), max(0, min(y, H - 120))
    assert np.array_equal(shown[y:y + 120, x:x + 200], o[..., :3])
    # pushed: from the photo's own numbers, the same for both sides
    b = post(app, "picture", id=t["id"], d=2, e=3, w=200, h=120, how="e")
    q = np.frombuffer(b[4:], np.uint8).reshape(2, h, w, 4)
    want = imaging.to8(imaging.to_srgb16(push.pushed(px, "e")))[y:y + 120, x:x + 200]
    assert np.array_equal(q[0][..., :3], want) and not np.array_equal(q[0], q[1])
    assert app.sheet.public()["tiles"][0]["spot"]["score"] == t["spot"]["score"]       # never part of the verdict

    # the scores follow the distance, and a distance seen before is there at once
    post(app, "sheet", d=0.3, e=3, kinds=["tiff"])
    low = ready(app, 0.3)
    assert [x["id"] for x in low["tiles"]] == [x["id"] for x in s["tiles"]]
    assert np.mean([x["spot"]["score"] for x in low["tiles"]]) > np.mean([x["spot"]["score"] for x in s["tiles"]]) + 3
    assert all(x["spot"] for x in post(app, "sheet", d=2, e=3, kinds=["tiff"])["tiles"])
    post(app, "sheet", d=0, e=3, kinds=["tiff"])
    assert {x["spot"]["score"] for x in ready(app, 0.0)["tiles"]} == {100.0}

    # twelve others: those that were not shown, then from the beginning
    post(app, "sheet", d=2, e=3, kinds=["tiff"], others=True)
    more = ready(app, 2.0)
    assert len(more["tiles"]) == 3 and not {x["id"] for x in more["tiles"]} & {x["id"] for x in s["tiles"]}
    post(app, "sheet", d=2, e=3, kinds=["tiff"], others=True)
    assert len(ready(app, 2.0)["tiles"]) == 12
    assert before == {f.name: (f.read_bytes(), f.stat().st_mtime_ns) for f in folder.iterdir()}
    assert [p.name for p in folder.parent.iterdir() if p.name not in ("data", folder.name)] == []


def test_a_changed_distance_cancels_the_sheet(app, folder):
    app.open_paths([str(folder)])
    post(app, "sheet", d=1, e=9, kinds=["tiff"])
    until(lambda: any(lane[1] and lane[1].holders[0][0] for lane in app.sheet.lanes))
    work = [lane[1] for lane in app.sheet.lanes if lane[1]]
    t = time.time()
    post(app, "sheet", d=0.5, e=3, kinds=["tiff"])
    assert time.time() - t < 1 and all(m.killed for m in work)
    s = ready(app, 0.5)
    assert all(x["spot"] for x in s["tiles"])
    assert sum((1.0, 9) in x.spots for x in app.sheet.tiles) < 12                  # nobody finished the old ones
    # a late question about the photo that was left must not stop the sheet
    i = s["tiles"][0]["id"]
    post(app, "open", id=i, turn=1)
    post(app, "sheet", d=3, e=4, kinds=["tiff"], turn=2)
    assert post(app, "want", id=i, d=1, e=3, turn=1)["state"] == "new"
    post(app, "sheet", do="rest", turn=1)
    assert app.sheet.on and app.compare.target is None
    ready(app, 3.0)
    post(app, "want", id=i, d=1, e=3, turn=3)                                      # it came before its "rest"
    assert not app.sheet.on and app.compare.target
    post(app, "sheet", do="rest", turn=3)
    # and nothing goes on once a photo is opened
    post(app, "sheet", d=3, e=9, kinds=["tiff"])
    until(lambda: any(lane[1] for lane in app.sheet.lanes))
    post(app, "open", id=s["tiles"][0]["id"])
    assert not app.sheet.on
    until(lambda: not any(lane[1] for lane in app.sheet.lanes), 10)


def test_the_sheet_agrees_with_the_verdict(app, tmp_path, monkeypatch):
    """The same measure: the sheet's place may miss the worst one, it must not
    find a worse one that the verdict does not know."""
    d = tmp_path / "two"
    d.mkdir()
    for n in (1, 2):
        write(d / f"{n}.tif", picture(n, 0.4, 2500, 1500, 1100))
    app.open_paths([str(d)])
    post(app, "sheet", d=2, e=5, kinds=["tiff"])
    for t in ready(app, 2.0)["tiles"]:
        post(app, "open", id=t["id"])
        post(app, "want", id=t["id"], d=2, e=5)
        r = app.compare.photos[t["id"]].results[(2.0, 5)]
        until(lambda: r.score is not None)
        assert abs(r.score - t["spot"]["score"]) < 4
        assert r.worst[0][3] in ("dark", "smooth", "grain", "fine")


def test_a_black_corner_is_not_the_hardest_place(app, tmp_path):
    a = picture(5, 0.4, 1500, 1500, 1100)
    a[:, :700] = np.random.default_rng(1).integers(0, 700, (1100, 700, 3))
    write(tmp_path / "a.tif", a)
    write(tmp_path / "b.tif", picture(6))
    app.open_paths([str(tmp_path / "a.tif"), str(tmp_path / "b.tif")])
    post(app, "sheet", d=2, e=3, kinds=["tiff"])
    s = ready(app, 2.0)
    assert next(t for t in s["tiles"] if t["name"] == "a.tif")["spot"]["x"] > 600


def test_bad_requests(app, folder):
    app.open_paths([str(folder)])
    wait_done(app.col)
    i = app.col.items[1].id
    assert ask(app, "POST", "/api/picture", {"id": "c0-0", "d": 1, "w": 9, "h": 9})[0] == 404
    assert ask(app, "POST", "/api/picture", {"id": i, "d": 1, "w": 99, "h": 99})[1] == b""      # not made yet
    assert ask(app, "POST", "/api/picture", {"id": i, "d": 1, "w": 99, "h": 99, "how": "x"})[0] == 400
    post(app, "open", id=i)
    assert ask(app, "POST", "/api/want", {"id": i, "d": 1, "how": "--delete"})[0] == 400
    assert ask(app, "POST", "/api/open", {"id": i + "@../../x"})[0] == 404


# --- the push in Compare ------------------------------------------------------------------------------

def test_pushed_tiles_come_from_the_photos_own_pixels(app, folder):
    app.open_paths([str(folder)])
    wait_done(app.col)
    it = next(i for i in app.col.items if i.name == "p03.tif")
    p = post(app, "open", id=it.id)
    post(app, "want", id=it.id, d=1, e=3, view=[0, 0, 400, 300, 0], how="e")
    ph = app.compare.photos[it.id]
    r = ph.results[(1.0, 3)]
    whole = lambda side: any(q.rect is None and q.whole for q in side.pushed)
    until(lambda: whole(ph) and whole(r) and r.score is not None)
    n = 256 * 256 * 3
    tile = lambda **b: np.frombuffer(post(app, "tiles", id=it.id, l=0, tiles=[[0, 0]], **b)[1:], np.uint8).reshape(256, 256, 3)
    px = imaging.read_tiff(it.path)
    want = imaging.to8(imaging.to_srgb16(push.pushed(px, "e")))[:256, :256]
    o, q = tile(which="o", how="e"), tile(which="r", d=1, e=3, how="e")
    assert np.array_equal(o, want) and not np.array_equal(o, q)
    res = imaging.read_result(r.file, px)
    assert np.array_equal(q, imaging.to8(imaging.to_srgb16(push.pushed(res, "e")))[:256, :256])
    assert np.array_equal(tile(which="o"), imaging.to8(imaging.to_srgb16(px))[:256, :256])
    score = r.score
    post(app, "want", id=it.id, d=1, e=3, how="")
    assert r.score == score and not ph.pushed and not r.pushed                    # gone from memory with the push
    assert len(post(app, "tiles", id=it.id, l=0, tiles=[[0, 0]], which="o", how="e")) == 1 and p["w"] and n


# --- the small copy ---------------------------------------------------------------------------------------

def copy(app, i, long, sharpen):
    return post(app, "open", id=i, copy={"long": long, "sharpen": sharpen})


@pytest.mark.parametrize("long", [400, 560])
@pytest.mark.parametrize("sharpen", ["none", "screen", "print"])
def test_the_copy_in_compare_is_the_copy_convert_writes(app, folder, tmp_path, long, sharpen):
    f = folder / "p04.tif"
    app.open_paths([str(f)])
    wait_done(app.col)
    i = app.col.items[0].id
    p = copy(app, i, long, sharpen)
    assert p["id"] == f"{i}@{long}-{sharpen}" and max(p["w"], p["h"]) == long and p["copy"]["long_side"] == long
    post(app, "want", id=p["id"], d=1, e=4)
    r = app.compare.photos[p["id"]].results[(1.0, 4)]
    until(lambda: r.score is not None)
    assert 0 < r.score < 100
    post(app, "want", id=p["id"], d=0, e=4)
    same = app.compare.photos[p["id"]].results[(0.0, 4)]
    until(lambda: same.score is not None)
    assert same.identical
    assert Path(same.file).parent.name == "0_4"                                    # the size is that of the effort asked for, not of the quick one
    app.outs["phone"] = str(tmp_path / "phone")
    post(app, "run", task="phone", kinds=["tiff"], opts={"d": 1, "e": 4, "long": long, "sharpen": sharpen, "format": "jxl"})
    app.run.wait(120)
    made = imagecodecs.jpegxl_decode((tmp_path / "phone" / "p04.jxl").read_bytes())
    assert np.array_equal(made, imagecodecs.jpegxl_decode(Path(r.file).read_bytes()))
    # and what the screen is given are those pixels
    n = min(256, *made.shape[:2])
    tile = np.frombuffer(post(app, "tiles", id=p["id"], which="r", d=1, e=4, l=0, tiles=[[0, 0]])[1:], np.uint8).reshape(256, 256, 3)
    assert np.array_equal(tile[:n, :n], imaging.to8(imaging.to_srgb16(imaging.read_jxl(r.file, paths.tool("djxl"))))[:n, :n])


def test_a_photo_smaller_than_the_size_is_never_enlarged(app, folder, tmp_path):
    f = folder / "p04.tif"
    app.open_paths([str(f)])
    wait_done(app.col)
    it = app.col.items[0]
    p = copy(app, it.id, 3072, "screen")
    assert (p["w"], p["h"]) == (it.w, it.h)
    opts = {"long": 3072, "sharpen": "screen", "format": "jxl"}
    assert post(app, "plan", task="phone", kinds=["tiff"], opts=opts)["small"] == 1
    assert post(app, "plan", task="phone", kinds=["tiff"], opts={**opts, "long": 400})["small"] == 0
    app.outs["phone"] = str(tmp_path / "phone")
    post(app, "run", task="phone", kinds=["tiff"], opts=opts)
    app.run.wait(120)
    assert imaging.jxl_facts(tmp_path / "phone" / "p04.jxl")["w"] == it.w


def test_the_same_copy_without_its_sharpening(app, folder):
    app.open_paths([str(folder / "p04.tif")])
    wait_done(app.col)
    i = app.col.items[0].id
    p = copy(app, i, 400, "print")
    tile = lambda id_, **b: post(app, "tiles", id=id_, l=0, tiles=[[0, 0]], which="o", **b)
    mine = tile(p["id"])
    assert tile(p["id"], how="n") == mine                          # not made yet: its own original
    post(app, "bare", id=p["id"])
    bare = tile(p["id"], how="n")
    assert bare != mine and tile(p["id"]) == mine
    q = copy(app, i, 400, "none")                                  # it is there at once now
    assert tile(q["id"]) == bare
    assert ask(app, "POST", "/api/bare", {"id": q["id"]})[0] == 400       # nothing to take away
    assert ask(app, "POST", "/api/want", {"id": q["id"], "d": 1, "how": "n"})[0] == 400


def test_another_size_begins_with_the_same_lossless_photo(app, folder, monkeypatch):
    """The first half of the work is done once, and the copies made last stay."""
    started = []
    real = engine.Serve.__init__
    monkeypatch.setattr(engine.Serve, "__init__", lambda s, script, opts, **k: (started.append(tuple(opts)), real(s, script, opts, **k))[1])
    app.open_paths([str(folder / "p04.tif")])
    wait_done(app.col)
    i = app.col.items[0].id
    for long in (400, 500, 600):
        copy(app, i, long, "none")
    assert started.count(tuple(engine.passing_opts())) == 1
    run, calls = engine.run_recompressor, []
    monkeypatch.setattr(engine, "run_recompressor", lambda *a, **k: (calls.append(a), run(*a, **k))[1])
    first = app.compare.photos[f"{i}@400-none"]
    copy(app, i, 400, "none")
    assert app.compare.current is first and not [c for c in calls if (c[2], c[3]) == (0, 1)]


def test_a_size_that_is_overtaken_is_stopped(app, folder):
    write(folder / "large.tif", picture(2, w=5200, h=3600))
    app.open_paths([str(folder / "large.tif")])
    wait_done(app.col)
    i = app.col.items[0].id
    said = {}

    def go(long):
        said[long] = ask(app, "POST", "/api/open", {"id": i, "copy": {"long": long, "sharpen": "screen"}})
    c = app.compare
    first = threading.Thread(target=go, args=(4096,))
    first.start()
    p = until(lambda: next((q for q in c.opening if q.work.holders[1][0]), None))        # it is being resized
    child = p.work.holders[1][0]
    second = threading.Thread(target=go, args=(700,))
    second.start()
    first.join(30)
    assert child.killed and child.p.poll() is not None
    assert said[4096][0] == 409 and json.loads(said[4096][1])["error"] == "err.overtaken"
    second.join(120)
    assert said[700][0] == 200 and c.current.id == f"{i}@700-screen" and list(c.photos) == [c.current.id]
    # one that begins while the photo's lossless JXL is made leaves that alone; another photo does not
    third = threading.Thread(target=go, args=(4096,))
    third.start()
    until(lambda: c.opening)
    post(app, "open", id=i)
    third.join(30)
    assert said[4096][0] in (409, 200) and c.current.id == i and not c.opening


def test_the_copies_give_way_when_memory_is_short(app, folder, monkeypatch):
    app.open_paths([str(folder / "p04.tif")])
    wait_done(app.col)
    i = app.col.items[0].id
    post(app, "open", id=i)
    for long in (400, 420, 440):
        copy(app, i, long, "none")
    assert len(app.compare.photos) == 4
    monkeypatch.setattr(compare, "free_memory", lambda: 0)
    copy(app, i, 460, "none")
    assert list(app.compare.photos) == [f"{i}@440-none", f"{i}@460-none"]


# --- a JPEG: which sizes are a gain ---------------------------------------------------------------------------

def jpeg(path, seed, quality=90, w=960, h=704, **k):
    from PIL import Image
    Image.fromarray((picture(seed, 0.5, 1500, w, h) >> 8).astype(np.uint8)).save(path, quality=quality, **k)
    return path


def converted(app, out, task, kinds, **opts):
    """What Convert writes of the photos that are open."""
    app.outs[task] = str(out)
    post(app, "run", task=task, kinds=kinds, opts=opts)
    app.run.wait(180)
    assert not app.run.failed, app.run.failed
    return sorted(out.rglob("*.jxl"))


def judged(app, item, d, e=4, **copy):
    p = post(app, "open", id=item.id, **({"copy": copy} if copy else {}))
    post(app, "want", id=p["id"], d=d, e=e)
    r = app.compare.photos[p["id"]].results[(float(d), e)]
    until(lambda: r.state == "error" or r.score is not None or r.unmeasured)
    assert r.state == "done" and not r.unmeasured, (r.error, r.unmeasured)
    return app.compare.photos[p["id"]], r


def smooth(w=1200, h=800, grey=False):
    """Between its 8-bit steps, as a camera's sky is: there the two ways to read a JPEG part."""
    y, x = np.mgrid[0:h, 0:w]
    a = np.stack([90 + 60 * np.sin(x / 400 + c) * np.cos(y / 300) for c in ((0,) if grey else (0, 1, 2))], -1)
    return np.clip(a + np.random.default_rng(4).normal(0, 0.6, a.shape), 0, 255).astype(np.uint8).squeeze()


@pytest.mark.parametrize("kind", ["jpeg", "adobe jpeg", "grey jpeg", "archive", "master"])
@pytest.mark.parametrize("d", [0.05, 1])
def test_the_size_in_compare_is_that_of_the_file_convert_writes(app, tmp_path, kind, d):
    """A copy at a distance: the same command, so the same file; and the folder's estimate is near it."""
    from PIL import Image
    d_, f = tmp_path / "in 写真", tmp_path / "in 写真" / ("a.jpg" if "jpeg" in kind else "a.jxl")
    d_.mkdir()
    src = tmp_path / "a.jpg"
    Image.fromarray(smooth(grey="grey" in kind)).save(src, quality=90, **({"icc_profile": imagecodecs.cms_profile("adobergb")} if "adobe" in kind else {}))
    if "jpeg" in kind:
        src.replace(f)
    elif kind == "archive":
        f.write_bytes(imagecodecs.jpegxl_encode_jpeg(src.read_bytes()))
    else:
        s = engine.Serve(engine.ENCODER, engine.encoder_opts(0, 1))
        s.job(write(tmp_path / "a.tif", picture(3)), d_)
        s.close()
    app.open_paths([str(d_)])
    wait_done(app.col)
    it = app.col.items[0]
    app.compare.prefetch = False
    p, r = judged(app, it, d)
    assert not r.kept
    made, = converted(app, tmp_path / "out", "srgb", [it.kind], d=d, e=4, format="jxl")
    assert abs(r.size - made.stat().st_size) < 400                                 # the notes in it name another folder
    a, b = (imagecodecs.jpegxl_decode(Path(x).read_bytes()) for x in (r.file, made))
    assert np.array_equal(a, b)
    seen = imaging.to8(imaging.to_srgb16(imaging.read_jxl(made, paths.tool("djxl"))))
    assert np.array_equal(r.shown.levels[0], seen)
    est = app.estimator.estimate([it], d, 4, copies=True)
    assert abs(est["size"] - made.stat().st_size) < 0.25 * made.stat().st_size + 5000, (est, made.stat().st_size)      # (some KB of notes)


def test_the_size_without_loss_is_made_last_and_gives_way(app, tmp_path, monkeypatch):
    """Of a TIFF, at any effort: it begins after every other size, with what nobody else wants of the processor, and is
    ended at once by a conversion, by Sync or by another wish; it begins again when they are over."""
    made, hold = [], threading.Event()
    real = engine.Serve

    class Serve(real):
        def __init__(self, script, opts, low=False, **k):
            self.d = float(opts[opts.index("--distance") + 1])
            made.append((self.d, low))
            super().__init__(script, opts, low=low, **k)

        def job(self, src, out):
            while self.d == 0 and not hold.is_set() and not self.child.killed:             # as long as a large scan takes
                time.sleep(0.01)
            return super().job(src, out)
    monkeypatch.setattr(engine, "Serve", Serve)
    app.compare.choose("always")
    app.open_paths([str(write(tmp_path / "a.tif", picture(3)))])
    wait_done(app.col)
    i = app.col.items[0].id
    post(app, "open", id=i)
    post(app, "want", id=i, d=1, e=9)
    p = app.compare.photos[i]
    zero = lambda: [m for m in made if m[0] == 0]
    until(lambda: zero() and all(p.result(d, 9).state == "done" for d in compare.STOPS if d), 300)      # none of them waits for it
    assert p.result(1.0, 9).score is not None and p.result(0.0, 9).state == "running"
    assert zero() == [(0.0, True if app.compare.side > 1 else engine.LAST)] and engine.LAST not in [m[1] for m in made if m[0]]
    app.compare.paused = True                                       # a conversion begins
    until(lambda: not app.compare.jobs, 10)
    time.sleep(0.3)
    assert len(zero()) == 1 and p.result(0.0, 9).state == "new"
    app.compare.paused = False
    until(lambda: len(zero()) == 2, 10)
    post(app, "want", id=i, d=3, e=9)                               # another wish
    until(lambda: p.result(3.0, 9).score is not None)
    hold.set()
    until(lambda: p.result(0.0, 9).size)
    assert p.result(0.0, 9).shown is None                           # its size only: nobody looks at it


def test_a_part_and_the_sheet_make_a_copy_from_what_convert_makes_it(app, tmp_path):
    """Bytes for a pixel: from the rounded pixels a smooth JPEG took far more."""
    from PIL import Image
    Image.fromarray(smooth()).save(tmp_path / "a.jpg", quality=90)
    app.open_paths([str(tmp_path / "a.jpg")])
    wait_done(app.col)
    app.compare.prefetch = False
    p, r = judged(app, app.col.items[0], 0.05)
    all_ = (0, 0, *p.wh)
    fine, rough = (app.compare.encode_piece(p, all_, 0.05, 4, [None], fine=x) for x in (True, False))
    assert abs(fine[1] / r.size - 1) < 0.1 and rough[1] > 1.15 * r.size, (fine[1], rough[1], r.size)
    assert fine[3] is None and p.fine.a.dtype == np.uint16 and p.px.a.dtype == np.uint8


def test_a_jpeg_that_cannot_be_packed_can_still_be_looked_at(app, tmp_path):
    from PIL import Image
    Image.fromarray(smooth(640, 480)).save(tmp_path / "a.jpg", quality=90)
    (tmp_path / "b.jpg").write_bytes(imagecodecs.jpeg8_encode(smooth(640, 480), level=90, subsampling="411"))
    app.open_paths([str(tmp_path / "b.jpg")])
    wait_done(app.col)
    app.compare.prefetch = False
    p, r = judged(app, app.col.items[0], 0.5)
    assert r.size and p.finer() is p.px


def test_what_convert_leaves_alone_comes_with_its_reason(app, tmp_path):
    """A lossy JXL at its own distance: made to look at, and Compare says that Convert does not make it."""
    s = engine.Serve(engine.ENCODER, engine.encoder_opts(0.5, 4))
    (tmp_path / "in").mkdir()
    s.job(write(tmp_path / "a.tif", picture(3)), tmp_path / "in")
    s.close()
    app.open_paths([str(tmp_path / "in")])
    wait_done(app.col)
    it = app.col.items[0]
    app.compare.prefetch = False
    for copy in ({}, {"long": 500, "sharpen": "screen"}):             # with fewer pixels it is made, whatever its distance was
        for d, kept in ((0.5, not copy), (0.1, not copy), (0, not copy), (1, False)):
            r = judged(app, it, d, **copy)[1]
            assert r.size and bool(r.kept) == kept == bool(r.public()["kept"]), (copy, d, r.kept)
            task = "phone" if copy else "srgb"
            out = tmp_path / f"out {task} {d}"
            assert bool(converted(app, out, task, ["jxl"], d=d, e=4, format="jxl", **copy)) != kept, (copy, d)
            assert len(app.run.kept) == kept
    assert "same distance d=0.5" in judged(app, it, 0.5)[1].kept


# --- grey pictures have profiles of their own -----------------------------------------------------------------

def grey_icc(gamma):
    """A grey profile as EPSON's scanner program writes it: one number for the
    curve, and the white of a screen. (With the white of paper libjxl has no
    name for it, and the scripts then keep it beside the picture.)"""
    fixed = lambda *v: b"".join(struct.pack(">i", round(x * 65536)) for x in v)
    name = b"Grey\0"
    tags = [(b"desc", b"desc\0\0\0\0" + struct.pack(">I", len(name)) + name + b"\0" * 79), (b"wtpt", b"XYZ \0\0\0\0" + fixed(0.9505, 1, 1.0891)),
            (b"cprt", b"text\0\0\0\0none\0\0\0\0"), (b"kTRC", b"curv\0\0\0\0" + struct.pack(">IHH", 1, round(gamma * 256), 0))]
    index, body = struct.pack(">I", len(tags)), b""
    for n, b in tags:
        b += b"\0" * (-len(b) % 4)
        index += n + struct.pack(">II", 132 + 12 * len(tags) + len(body), len(b))
        body += b
    head = bytearray(128)
    head[4:24], head[36:40], head[68:80] = b"lcms\x02\x10\0\0mntrGRAYXYZ ", b"acsp", fixed(0.9642, 1, 0.8249)
    head[:4] = struct.pack(">I", 128 + len(index) + len(body))
    return bytes(head) + index + body


def as_seen(a, gamma):
    """The stored grey numbers on an sRGB screen, by the two formulas alone."""
    light = (a / np.iinfo(a.dtype).max) ** gamma
    return np.where(light <= 0.0031308, light * 12.92, 1.055 * light ** (1 / 2.4) - 0.055) * 255


@pytest.mark.parametrize("gamma", [1.0, 1.8, 2.2])
@pytest.mark.parametrize("kind", ["jpeg", "tiff", "png", "jxl", "lossy jxl"])
def test_a_grey_picture_is_shown_by_its_own_profile(app, tmp_path, gamma, kind):
    """Both sides, the quick part, the resized copy, the small picture and the verdict."""
    from PIL import Image
    icc = grey_icc(gamma)
    a = np.repeat(np.linspace(30, 225, 640), 480).reshape(640, 480).T + np.random.default_rng(5).normal(0, 1, (480, 640))
    a8 = np.clip(a, 0, 255).astype(np.uint8)
    f = tmp_path / {"jpeg": "a.jpg", "tiff": "a.tif", "png": "a.png"}.get(kind, "a.jxl")
    if kind == "jpeg":
        Image.fromarray(a8).save(f, quality=95, icc_profile=icc)
        a8 = np.array(Image.open(f))
    elif kind == "tiff":
        write(f, a8.astype(np.uint16) * 257, icc=icc)
    elif kind == "png":
        f.write_bytes(imaging.make_png(a8, icc))
    else:                                                                          # a master
        (tmp_path / "t").mkdir()
        s = engine.Serve(engine.ENCODER, engine.encoder_opts(0.1 if "lossy" in kind else 0, 4, as_asked=True))
        s.job(write(tmp_path / "t" / "a.tif", a8.astype(np.uint16) * 257, icc=icc), tmp_path)
        s.close()
    want = as_seen(a8, gamma)
    near = lambda s, most: np.abs(s.astype(float) - want[..., None]).mean() < most
    app.open_paths([str(f)])
    wait_done(app.col)
    it = app.col.items[0]
    app.compare.prefetch = False
    p, r = judged(app, it, 0.5)
    assert p.px.a.ndim == 2 and near(p.shown.levels[0], 1.2) and near(r.shown.levels[0], 1.8) and r.score > 80, r.score
    part = app.compare.encode_part(p, (0, 0, 640, 480), 0.5, 4, [None])
    assert near(imaging.to8(imaging.to_srgb16(part)), 1.8)
    q, s = judged(app, it, 0.5, long=640, sharpen="none")
    assert near(q.shown.levels[0], 1.5) and near(s.shown.levels[0], 1.8) and s.score > 80, s.score
    small = np.array(Image.open(io.BytesIO(it.thumb())).convert("L")).astype(float)
    assert abs(small.mean() - want.mean()) < 2


def test_a_jpeg_without_loss_comes_before_the_verdict(app, tmp_path):
    app.open_paths([str(jpeg(tmp_path / "a.jpg", 1))])
    wait_done(app.col)
    i = app.col.items[0].id
    post(app, "open", id=i)
    app.compare.prefetch = False
    post(app, "want", id=i, d=0.1, e=9)
    r = app.compare.photos[i].results
    until(lambda: r[(0.1, 9)].score is not None)
    tells = [ev for ev in app.said if ev["t"] == "result" and ev["size"] and (ev["d"] == 0 or ev["measuring"])]
    assert tells[0]["d"] == 0 and r[(0.0, 9)].size < app.col.items[0].size


@pytest.mark.parametrize("kw", [{}, {"progressive": True}, {"subsampling": 0}])
def test_the_estimate_of_copies_of_jpegs_is_near_the_truth(app, tmp_path, kw):
    """Cut across its own blocks a JPEG was estimated at up to twice its size."""
    files = [jpeg(tmp_path / f"{n}.jpg", n, 80, **kw) for n in (1, 2)]
    app.open_paths([str(f) for f in files])
    wait_done(app.col)
    true = sum(f.stat().st_size for f in converted(app, tmp_path / "copies", "srgb", ["jpeg"], d=0.1, format="jxl"))
    e = app.estimator.estimate(app.col.items, 0.1, 7, copies=True)
    assert set(e["by"]) == {"jpeg"} and abs(e["size"] / true - 1) < 0.2
    assert true > 1.1 * sum(f.stat().st_size for f in files)                       # it would grow, and the page says so
    e = app.estimator.estimate(app.col.items, 0.1, 7)                              # as masters they are packed
    assert e["size"] == int(0.8 * sum(f.stat().st_size for f in files))


def test_the_estimate_of_a_scan_without_loss_is_near_the_truth(app, tmp_path):
    """8 bits kept as 16: made quickly, a sample of it said three times its size,
    and the page that the folder would grow."""
    r = np.random.default_rng(3)
    a = np.clip(picture(1, w=1400, h=1000) / 257 + r.normal(0, 3, (1000, 1400, 3)), 0, 255).astype(np.uint16) * 257
    write(tmp_path / "scan.tif", a)
    app.open_paths([str(tmp_path / "scan.tif")])
    wait_done(app.col)
    true = sum(f.stat().st_size for f in converted(app, tmp_path / "masters", "masters", ["tiff"], d=0))
    e = app.estimator.estimate(app.col.items, 0, 7)
    assert abs(e["size"] / true - 1) < 0.2, (e, true)


def test_masters_name_what_knows_no_distance(app, tmp_path):
    from PIL import Image
    write(tmp_path / "a.tif", picture(1))
    jpeg(tmp_path / "b.jpg", 2)
    Image.new("RGB", (64, 48)).save(tmp_path / "c.png")
    app.open_paths([str(tmp_path / n) for n in ("a.tif", "b.jpg", "c.png")])
    wait_done(app.col)
    p = post(app, "plan", task="masters", kinds=["tiff", "jpeg", "png"], opts={"d": 0.3})
    assert p["lossless"]["png"] == 1 and p["kinds"] == {"tiff": 1, "jpeg": 1, "png": 1}


# --- the blind test -----------------------------------------------------------------------------------------

def test_the_blind_test_is_noted_beside_the_verdict_and_can_be_forgotten(app, folder):
    app.open_paths([str(folder)])
    wait_done(app.col)
    i = app.col.items[2].id
    assert post(app, "open", id=i)["eyes"] == []
    me = dict(id=i, d=0.5, e=7, how="")
    r = post(app, "blind", right=5, **me)
    assert [(t["right"], t["of"], t["d"]) for t in r["eyes"]] == [(5, 8, 0.5)]
    post(app, "blind", right=8, **{**me, "how": "e"})
    r = post(app, "blind", right=7, **me)                                          # a second one takes its place
    assert sorted((t["right"], t["how"]) for t in r["eyes"]) == [(7, ""), (8, "e")]
    assert ask(app, "POST", "/api/blind", {**me, "right": 9})[0] == 400
    assert len(json.loads(paths.settings_file().read_text("utf-8"))["eyes"]) == 2   # there at the next start
    assert len(server.App._load_settings(app)["eyes"]) == 2
    app.open_paths([str(folder)])
    wait_done(app.col)
    i2 = app.col.items[2].id
    assert len(post(app, "open", id=i2)["eyes"]) == 2                               # known again by the file
    assert len(post(app, "blind", forget=True, **{**me, "id": i2})["eyes"]) == 1
    paths.settings_file().write_text(json.dumps({"eyes": [1, {"d": "x"}, None]}), "utf-8")
    assert server.App._load_settings(app)["eyes"] == []


def test_eight_rounds_everywhere():
    js = (paths.WEB_DIR / "blind.js").read_text("utf-8")
    assert f"N: {compare.ROUNDS}," in js


# --- the colours of a part ------------------------------------------------------------------------------------

def test_a_part_has_the_profile_the_decoder_says(app, tmp_path, monkeypatch):
    """From some profiles (a screen's) the pixels of a lossy JXL come back in
    another one. The quick part and the sheet took them for the photo's own,
    and a good result looked wrong."""
    from PIL import Image
    other = imagecodecs.cms_profile("adobergb")
    Image.fromarray((picture(3, 0.5, 300, 640, 480) >> 8).astype(np.uint8)).save(tmp_path / "a.png", icc_profile=imagecodecs.cms_profile("srgb"))
    p = compare.Photo(type("I", (), {"path": str(tmp_path / "a.png"), "kind": "png", "id": "x", "treat": ""})())
    p.read()
    read, calls = imaging.read_jxl, []
    monkeypatch.setattr(imaging, "read_jxl", lambda f, *a: (calls.append(f), imaging.Pixels(read(f, *a).a, other))[1])
    for d, icc in ((0.1, other), (1, other), (0, p.px.icc)):
        assert app.compare.encode_part(p, (0, 0, 640, 480), d, 3, [None]).icc == icc
    assert len(calls) == 1 and not Path(calls[0]).exists()                      # asked once, and nothing left behind
