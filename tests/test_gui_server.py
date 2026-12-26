"""The window's server (gui/): who may talk to it, which files it can reach,
and that no command it builds can delete, move or overwrite."""
import http.client
import json
import os
import sys
import time
import types
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
tifffile = pytest.importorskip("tifffile")
pytest.importorskip("imagecodecs")

from gui import compare, convert, engine, imaging, library, measure, parts, paths, server, shell  # noqa: E402


@pytest.fixture
def photos(tmp_path):
    d = tmp_path / "Kyoto [final]"
    (d / "sub").mkdir(parents=True)
    y, x = np.mgrid[0:96, 0:128]
    a = np.stack([x * 500, y * 600, (x + y) * 250], -1).astype(np.uint16)
    for n in ("a.tif", "sub/b.tif"):
        tifffile.imwrite(d / n, a, photometric="rgb", software="Capture One")
    (d / "notes.txt").write_text("not a photo")
    return d


@pytest.fixture
def app(tmp_path, monkeypatch, photos):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    a = server.App(shell.NoShell())
    s, url = server.serve(a)
    a.port = s.server_address[1]
    yield a
    s.shutdown()
    a.close()


def ask(app, method, path, body=None, token=True, **headers):
    c = http.client.HTTPConnection("127.0.0.1", app.port, timeout=30)
    h = {"Host": f"127.0.0.1:{app.port}"}
    if token:
        h["X-Token"] = app.token
    h.update({k.replace("_", "-"): v for k, v in headers.items()})
    c.request(method, path, json.dumps(body) if body is not None else None, h)
    r = c.getresponse()
    return r.status, r.read()


def test_words_of_a_folder_that_was_left_are_not_told(app):
    told = []
    app.notify = told.append
    app.col = types.SimpleNamespace(id="c2")
    app._words(types.SimpleNamespace(id="c1"), {"c1-0": ["lossy", 0]})
    app._words(app.col, {"c2-0": ["lossless", 16]})
    assert told == [{"t": "words", "id": "c2", "words": {"c2-0": ["lossless", 16]}}]
    app.col = None


def test_after_its_picture_a_photo_is_looked_at(app, photos, monkeypatch):
    app.open_paths([str(photos)])
    end = time.monotonic() + 60
    while not app.col.done and time.monotonic() < end:
        time.sleep(0.02)
    seen = []
    monkeypatch.setattr(app.col, "looked", seen.append)
    it = app.col.items[0]
    st, b = ask(app, "GET", f"/api/thumb?id={it.id}")
    assert st == 200 and b[:2] == b"\xff\xd8"
    while not seen and time.monotonic() < end:
        time.sleep(0.02)
    assert seen == [it]


# --- the door --------------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/app.css", "/api/state", "/api/events", "/api/thumb?id=c1-0"])
def test_nothing_without_the_token(app, path):
    assert ask(app, "GET", path, token=False)[0] == 403
    assert ask(app, "GET", path, token=False, X_Token="wrong")[0] == 403


def test_a_post_needs_the_token_in_the_header(app):
    assert ask(app, "POST", f"/api/settings?t={app.token}", {}, token=False)[0] == 403
    assert ask(app, "POST", "/api/settings", {})[0] == 200


@pytest.mark.parametrize("n", [2, 5000, server.MAX_BODY, server.MAX_BODY + 1])
def test_what_is_refused_is_read_first(app, monkeypatch, n):
    """A line that is closed with something unread in it is broken off by Windows, and the 403 with it."""
    read, refuse, was = [], server.Handler._refuse, server.Handler.setup

    class Told:
        def __init__(self, f):
            self.f = f

        def __getattr__(self, k):
            return getattr(self.f, k)

        def read(self, n):
            b = self.f.read(n)
            read.append(len(b))
            return b

    def setup(h):
        was(h)
        h.rfile = Told(h.rfile)

    def refused(h, status):
        read.append(status)
        refuse(h, status)
    monkeypatch.setattr(server.Handler, "setup", setup)
    monkeypatch.setattr(server.Handler, "_refuse", refused)
    c = http.client.HTTPConnection("127.0.0.1", app.port, timeout=30)
    try:
        c.putrequest("POST", "/api/settings")
        c.putheader("Content-Length", str(n))
        c.endheaders()
        c.send(b"x" * min(n, server.MAX_BODY))
        assert c.getresponse().status == 403
    finally:
        c.close()
    assert read == [min(n, server.MAX_BODY), 403]


def test_who_promises_more_than_comes_is_not_waited_for(app):
    c = http.client.HTTPConnection("127.0.0.1", app.port, timeout=30)
    try:
        c.putrequest("POST", "/api/settings")
        c.putheader("Content-Length", "9")
        c.endheaders()
        assert c.getresponse().status == 403
    finally:
        c.close()


def test_foreign_host_and_origin_are_refused(app):
    assert ask(app, "GET", "/api/state", Host="evil.example")[0] == 403
    assert ask(app, "GET", "/api/state", Host=f"localhost:{app.port}")[0] == 403
    assert ask(app, "GET", "/api/state", Origin="http://evil.example")[0] == 403
    assert ask(app, "GET", "/api/state", Sec_Fetch_Site="cross-site")[0] == 403
    assert ask(app, "GET", "/api/state", Origin=f"http://127.0.0.1:{app.port}")[0] == 200


def test_listens_on_this_computer_only(app):
    s, url = server.serve(app)
    try:
        assert s.server_address[0] == "127.0.0.1" and urlsplit(url).hostname == "127.0.0.1"
    finally:
        s.shutdown()


@pytest.mark.parametrize("path", [
    "/../jxl_photo.py", "/..%2fjxl_photo.py", "/%2e%2e/server.py", "/server.py", "/C:/Windows/win.ini",
    "/web/../server.py", "/strings.json/../../server.py", "//server/share/a.js", "/.git", "/con"])
def test_static_files_only_from_the_page_folder(app, path):
    assert ask(app, "GET", path)[0] == 404


def test_the_page_loads_nothing_from_outside(app):
    st, body = ask(app, "GET", "/")
    assert st == 200 and app.token.encode() in body
    for f in paths.WEB_DIR.rglob("*"):
        if f.suffix in (".html", ".css", ".js"):
            text = f.read_text("utf-8")
            assert "http://" not in text and "https://" not in text, f.name


# --- only what the user picked ------------------------------------------------

def wait_done(col):
    import time
    end = time.time() + 60
    while not col.done and time.time() < end:
        time.sleep(0.02)
    assert col.done


def test_only_ids_of_picked_photos(app, photos, tmp_path):
    other = tmp_path / "secret.tif"
    tifffile.imwrite(other, np.zeros((16, 16), np.uint8))
    assert ask(app, "POST", "/api/open", {"id": "c1-0"})[0] == 404        # nothing picked yet
    app.open_paths([str(photos)])
    wait_done(app.col)
    assert sorted(i.name for i in app.col.items) == ["a.tif", "b.tif"] and app.col.other == 1
    for bad in (str(other), "../secret.tif", "", None, 0, "c1-99"):
        assert ask(app, "POST", "/api/open", {"id": bad})[0] == 404
    assert ask(app, "GET", "/api/thumb?id=" + "c0-0")[0] == 404
    assert ask(app, "GET", f"/api/thumb?id={app.col.items[0].id}")[0] == 200


def test_the_page_cannot_name_a_folder(app, photos):
    app.open_paths([str(photos)])
    wait_done(app.col)
    st, b = ask(app, "POST", "/api/plan", {"task": "masters", "kinds": ["tiff"], "out": "C:\\Windows",
                                          "opts": {"out": "C:\\Windows"}})
    p = json.loads(b)
    assert st == 200 and p["todo"] == 2
    assert p["out"] == str(photos.parent / "Kyoto [final] - JXL masters")
    assert not os.path.exists(p["out"])                                     # a plan writes nothing


def test_dropped_names_match_all_or_nothing():
    sel = [r"E:\a\one.tif", r"E:\b\two.tif", r"E:\c\two.tif"]
    assert shell.match_dropped(["ONE.tif"], sel) == [r"E:\a\one.tif"]
    assert shell.match_dropped(["one.tif", "gone.tif"], sel) == []
    assert shell.match_dropped(["two.tif"], sel) == []                       # which of the two?
    assert shell.match_dropped(["one.tif"], []) == []


# --- the commands ----------------------------------------------------------------

def every_command():
    for d in (0, 0.05, 0.1, 1, 5):
        for flag in (False, True):
            yield engine.encoder_opts(d, 7, as_asked=flag, verify=not flag)
        yield engine.pixels_to_jxl_opts(d, 9)
        yield engine.recompress_cmd("E:/x/a.jxl", "E:/y", d, 7)[2:]
        yield engine.recompress_cmd("E:/x/a.jxl", "E:/y", d, 7, as_asked=True)[2:]
        yield engine.recompress_cmd("E:/x/a.jxl", "E:/y", d, 7, icc="sRGB", long_side=2048, sharpen="screen")[2:]
    yield engine.jpeg_master_opts(7)
    yield engine.decoder_opts()
    yield engine.jpeg_back_opts()
    for s in ("none", "screen", "print"):
        yield engine.copy_opts(85, 2048, s)


def test_no_command_deletes_moves_or_overwrites():
    n = 0
    for c in every_command():
        engine.check(c)
        assert not [a for a in c if any(w in str(a).lower() for w in
                                       ("delete", "overwrite", "sync", "move", "restamp", "clean"))]
        n += 1
    assert n > 20


@pytest.mark.parametrize("bad", ["--delete-source", "--delete-skipped", "--delete-confirm-off", "--overwrite",
                                 "--sync", "--move-originals", "--no-overwrite-guard", "--restamp-moved",
                                 "--clean-staging", "--on-imperfect=all", "--strip"])
def test_the_gate_refuses(bad):
    with pytest.raises(engine.Refused):
        engine.check(["x", bad])
    with pytest.raises(engine.Refused):
        engine.Serve(engine.ENCODER, ["--mode", "0", bad])


@pytest.mark.parametrize("out", ["", None, "E:/x", "E:/x/", "e:\\X"])
def test_the_recompressor_never_runs_in_place(out):
    with pytest.raises(engine.Refused):
        engine.recompress_cmd("E:/x/a.jxl", out, 1, 7)


def test_command_options_exist_in_the_scripts():
    """A renamed option would fail on the first photo; this says so earlier."""
    import subprocess
    helps = {s: subprocess.run(paths.script_command(s) + ["--help"], capture_output=True, text=True,
                               encoding="utf-8", env=paths.child_env()).stdout
             for s in (engine.ENCODER, engine.TRANSCODER, engine.RECOMPRESSOR, engine.DECODER)}
    uses = [(engine.ENCODER, engine.encoder_opts(1, 7, True, True)),
            (engine.TRANSCODER, engine.jpeg_master_opts(7)), (engine.TRANSCODER, engine.pixels_to_jxl_opts(1, 7)),
            (engine.TRANSCODER, engine.copy_opts(90, 2048, "screen")),
            (engine.DECODER, engine.decoder_opts()), (engine.TRANSCODER, engine.jpeg_back_opts()),
            (engine.RECOMPRESSOR,
             engine.recompress_cmd("E:/x/a.jxl", "E:/y", 1, 7, "sRGB", 2048, "screen", as_asked=True)[2:])]
    for script, opts in uses:
        for a in opts:
            if str(a).startswith("--"):
                assert a in helps[script], (script, a)


def test_options_from_the_page_are_bounded():
    o = convert.clean_options("masters", {"d": -3, "e": 99, "lanes": 500, "delete": True})
    assert (o["d"], o["e"], o["lanes"]) == (0.0, 9, convert.lanes_most()) and "delete" not in o
    assert convert.clean_distance(0.04) == 0.05 and convert.clean_distance(99) == 25
    assert [convert.clean_distance(d) for d in (0, 0.01, 3, 7.333, 10, 25)] == [0, 0.05, 3, 7.33, 10, 25]
    o = convert.clean_options("phone", {"sharpen": "--overwrite", "format": "x", "quality": 0, "long": 1})
    assert (o["sharpen"], o["format"], o["quality"], o["long"]) == ("none", "jpeg", 40, 320)


def test_the_run_is_refused_when_a_script_is_set_to_delete(app, photos):
    app.open_paths([str(photos)])
    wait_done(app.col)
    app.about_known.wait(60)
    app.about = {"unsafe": ["jxl_tiff_encoder.DELETE_SOURCE"]}
    st, b = ask(app, "POST", "/api/run", {"task": "masters", "kinds": ["tiff"]})
    assert st == 400 and json.loads(b)["error"] == "err.unsafe"


# --- plans and runs -----------------------------------------------------------------

def test_what_is_there_is_named_and_kept(app, photos):
    out = photos.parent / "Kyoto [final] - JXL masters"
    out.mkdir()
    (out / "A.JXL").write_bytes(b"mine")
    app.open_paths([str(photos)])
    wait_done(app.col)
    p = json.loads(ask(app, "POST", "/api/plan", {"task": "masters", "kinds": ["tiff"]})[1])
    assert p["todo"] == 1 and not p["exists"] and [(x["name"], x["why"]) for x in p["notfor"]] == [("a.tif", "why.there_damaged")]      # (whatever it is, it is no JXL of this photo)


def test_two_photos_never_share_an_output(tmp_path):
    items = []
    for n in ("x.tif", "x.jpg", "x.tiff"):
        it = library.Item(n, str(tmp_path / n), "", 1)
        items.append(it)
    p = convert.Plan(items, "masters", {}, str(tmp_path / "out"))
    assert len(p.todo) == 1 and len(p.clash) == 2


@pytest.mark.skipif(not (paths.tool("cjxl") and paths.tool("djxl") and paths.tool("exiftool")), reason="needs the tools")
def test_a_real_run_keeps_the_shape_and_the_originals(app, photos):
    before = {f: f.read_bytes() for f in photos.rglob("*") if f.is_file()}
    app.open_paths([str(photos)])
    wait_done(app.col)
    assert ask(app, "POST", "/api/run", {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0}})[0] == 200
    app.run.wait(120)
    r = app.run.public()
    assert (r["ok"], r["failed_n"]) == (2, 0), r
    out = photos.parent / "Kyoto [final] - JXL masters"
    made = {f.relative_to(out).as_posix() for f in out.rglob("*") if f.is_file()}
    assert made == {"a.jxl", "sub/b.jxl"}
    assert before == {f: f.read_bytes() for f in photos.rglob("*") if f.is_file()}
    a, b = imaging.read_tiff(photos / "a.tif"), None
    b = imaging.read_result(out / "a.jxl", a)
    assert np.array_equal(a.a, b.a)
    again = json.loads(ask(app, "POST", "/api/plan", {"task": "masters", "kinds": ["tiff"]})[1])
    assert again["todo"] == 0 and again["exists_n"] == 2


@pytest.mark.skipif(not (paths.tool("cjxl") and paths.tool("djxl")), reason="needs the tools")
def test_a_damaged_photo_does_not_stop_the_estimate(app, photos):
    rng = np.random.default_rng(1)
    a = rng.integers(0, 65535, (400, 400, 3), np.uint16)
    tifffile.imwrite(photos / "cut.tif", a, photometric="rgb", software="Capture One")
    with open(photos / "cut.tif", "r+b") as f:
        f.truncate(300_000)
    app.open_paths([str(photos)])
    wait_done(app.col)
    r = app.estimator.estimate(app.col.items, 0.5, 7)
    assert r and r["from"] == 2 and r["size"] > 0


# --- the measure -----------------------------------------------------------------------

MEASURES = bool(paths.tool("butteraugli_main") and paths.tool("ssimulacra2"))
measures = pytest.mark.skipif(not MEASURES, reason="needs libjxl's measuring programs (on PATH, or a build)")


def picture(h=700, w=1500, seed=1):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w]
    a = np.stack([x * 20 + 9000, y * 30 + 9000, (x + y) * 10 + 9000], -1) + rng.normal(0, 900, (h, w, 1))
    return np.clip(a, 0, 65535).astype(np.uint16)


@measures
def test_the_worst_part_is_where_the_change_is(app):
    o = picture()
    r = o.copy()
    r[400:464, 1200:1264] = np.clip(r[400:464, 1200:1264].astype(int) + 3500, 0, 65535)
    v, at = measure.measure(o, r)
    assert v.shape == (88, 188)
    x, y, s = at[0]
    assert abs(x - 1232) < 130 and abs(y - 432) < 130
    assert s == min(p[2] for p in at) < 90
    assert [p[2] for p in at] == sorted(p[2] for p in at)          # the first place is the one the verdict speaks of
    assert v[:, :100].max() < 0.01 < 1 < v[50:58, 150:158].mean()


@measures
def test_tiles_give_the_map_of_the_whole_photo(app, monkeypatch):
    rng = np.random.default_rng(2)
    o = picture(1100, 1300)
    r = np.clip(o + rng.normal(0, 700, o.shape), 0, 65535).astype(np.uint16)
    monkeypatch.setattr(measure, "TILE", 500)
    tiles = measure.visibility_map(o, r)
    monkeypatch.setattr(measure, "TILE", 5000)
    assert np.allclose(tiles, measure.visibility_map(o, r), atol=1e-5)


@measures
def test_the_same_pixels_need_no_measuring(app, monkeypatch):
    o = picture(300, 300)
    monkeypatch.setattr(engine, "run_bytes", lambda *a, **k: pytest.fail("a program was started"))
    v, at = measure.measure(o, o.copy())
    assert not v.any() and at == []
    assert measure.region_score(o, o.copy(), v, (10, 10, 200, 200)) == 100.0


@measures
def test_measuring_stops_at_once(app):
    import threading
    import time
    o = picture(2600, 2600)
    r = np.clip(o.astype(int) + 500, 0, 65535).astype(np.uint16)
    holder, out = [None], []

    def go():
        try:
            measure.measure(o, r, holder)
            out.append("finished")
        except InterruptedError:
            out.append("stopped")
    t = threading.Thread(target=go)
    t.start()
    while not (holder[0] and any(h[0] for h in holder[0].holders)):
        time.sleep(0.005)
    t0 = time.time()
    holder[0].kill()
    t.join(20)
    assert out == ["stopped"] and time.time() - t0 < 6
    assert not list((paths.cache_dir() / "measure").iterdir())              # and leaves nothing


def test_a_child_that_starts_while_its_group_is_stopped_is_stopped_too(app):
    import time
    many = engine.Many(1)
    many.kill()                                                              # it had no child yet
    t0 = time.time()
    with pytest.raises(InterruptedError):
        engine.run_bytes([sys.executable, "-c", "import time; time.sleep(30)"], None, many.holders[0])
    assert time.time() - t0 < 10


def test_a_failed_measure_is_said_and_not_a_verdict(app, monkeypatch, tmp_path):
    c, p = app.compare, types.SimpleNamespace(id="x", item=types.SimpleNamespace(id="x"), s16=picture(64, 64))
    r = compare.Result(1.0, 7)
    c.target = (p, 1.0, 7)
    monkeypatch.setattr(c, "_pixels", lambda *a: p.s16)
    monkeypatch.setattr(measure, "measure", lambda *a: (_ for _ in ()).throw(RuntimeError("no such program")))
    c._measure(p, r, [None])
    assert r.score is None and r.unmeasured == "no such program" and not r.measuring
    c.target = None
    r.unmeasured = ""
    c._measure(p, r, [None])                                                 # nobody looks: nothing starts
    assert r.unmeasured == ""


@pytest.mark.skipif(not (MEASURES and paths.tool("cjxl") and paths.tool("exiftool")), reason="needs the tools")
def test_a_changed_distance_cancels_and_the_verdict_comes_with_its_map(app, tmp_path):
    import time
    d = tmp_path / "p"
    d.mkdir()
    tifffile.imwrite(d / "a.tif", picture(1400, 1800), photometric="rgb", software="Capture One")
    app.open_paths([str(d)])
    wait_done(app.col)
    i = app.col.items[0].id
    assert ask(app, "POST", "/api/open", {"id": i})[0] == 200
    want = lambda x: json.loads(ask(app, "POST", "/api/want", {"id": i, "d": x, "e": 3})[1])
    res = lambda x: app.compare.photos[i].results[(x, 3)]

    def until(f):
        end = time.time() + 90
        while not f():
            assert time.time() < end
            time.sleep(0.005)
    want(2)
    until(lambda: res(2.0).measuring)
    want(0.5)
    until(lambda: res(0.5).score is not None)
    assert res(2.0).score is None and not res(2.0).measuring                # nobody waited for it
    st, m = ask(app, "POST", "/api/map", {"id": i, "d": 0.5, "e": 3})
    assert st == 200 and len(m) == 175 * 225 and max(m) > 0
    assert ask(app, "POST", "/api/map", {"id": i, "d": 2, "e": 3})[1] == b""
    want(2)
    until(lambda: res(2.0).score is not None)
    assert res(2.0).score < res(0.5).score <= 100
    s = json.loads(ask(app, "POST", "/api/region", {"id": i, "d": 2, "e": 3, "rect": [0, 0, 300, 200]})[1])["score"]
    assert 0 < s <= 100


def test_strings_are_complete():
    import re
    words = parts.words()
    for k, v in words.items():
        assert v.get("en") and v.get("pt"), k
        assert set(re.findall(r"\{\w+\}", v["en"])) == set(re.findall(r"\{\w+\}", v["pt"])), k
    html = parts.index()
    js = "".join(f.read_text("utf-8") for f in paths.WEB_DIR.glob("*.js"))
    used = set(re.findall(r'data-(?:s|tip)="([^"]+)"', html)) | set(re.findall(r'(?<![\w.])t\("([\w.]+)"[,)]', js)) | \
        set(re.findall(r'"data-tip": "([^"]+)"', js))
    assert not used - set(words)
