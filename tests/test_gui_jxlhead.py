"""Whether the picture in a JXL is stored without loss (gui/jxlhead.py), on files
that cjxl makes here: "lossless" only where every pixel really comes back, and
nothing where it is not sure. And that the folder's question about JPEGs inside gives
the answer in the same visit of the file."""
import os
import random
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
imagecodecs = pytest.importorskip("imagecodecs")
pytest.importorskip("tifffile")

import jxl_photo_common as common  # noqa: E402
from gui import convert, engine, imaging as im, jxlhead, library, paths  # noqa: E402

NEW = paths.tool("cjxl") and Path(paths.tool("cjxl")).parent
OLD = Path(os.environ.get("JXLGUI_LIBJXL_0112") or r"C:\user_tools\libjxl\0.11.2")
TOOLS = [pytest.param(NEW, id="new"), pytest.param(OLD, id="0.11.2", marks=pytest.mark.skipif(not (OLD / "cjxl.exe").is_file(), reason="LOUD: no libjxl 0.11.2 here"))]
pytestmark = pytest.mark.skipif(not NEW or not paths.tool("djxl"), reason="needs cjxl and djxl")
WIDE = imagecodecs.cms_profile("rgb", whitepoint=[0.3457, 0.3585], gamma=2.2, primaries=[0.7347, 0.2653, 0.1596, 0.8404, 0.0366, 0.0001])


@pytest.fixture(scope="module")
def src(tmp_path_factory):
    d = tmp_path_factory.mktemp("src")
    r = np.random.default_rng(3)
    y, x = np.mgrid[0:300, 0:400]
    a = np.clip(np.stack([x * 120, y * 160, (x + y) * 76], -1) + r.normal(0, 700, (300, 400, 3)), 0, 65535).astype(np.uint16)
    eight = np.ascontiguousarray((a >> 8).astype(np.uint8))
    for k, v in {"rgb16": a, "rgb8": eight, "grey16": a[..., 0], "alpha16": np.dstack([a, a[..., 1]]), "tiny8": eight[:40, :60], "part8": eight[:100, :300]}.items():
        (d / f"{k}.png").write_bytes(imagecodecs.png_encode(np.ascontiguousarray(v)))
    (d / "icc16.png").write_bytes(im.make_png(a, WIDE))
    (d / "photo.jpg").write_bytes(imagecodecs.jpeg8_encode(eight, level=90))
    (d / "float.pfm").write_bytes(b"PF\n400 300\n-1.0\n" + (a / 65535).astype("<f4")[::-1].tobytes())
    return d


def make(src, tool, name, *opts, to="x.jxl"):
    f = src / to
    p = subprocess.run([str(tool / "cjxl.exe"), str(src / name), str(f), "--quiet", *opts], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return f


def word(f):
    """As the folder asks it (probe.py)."""
    r = engine.probe.ask(op="jpegs", files=[str(f)])
    return "JPEG" if r["kinds"] == ["jpeg"] else second(f)[0] if r["look"][0] else r["stored"][0]


def second(f):
    s = os.stat(f)
    return engine.probe.ask(op="words", files=[str(f)], was=[[s.st_size, s.st_mtime_ns]], within=1)["words"][0]


def comes_back(src, name, f):
    back = src / "back.png"
    subprocess.run([paths.tool("djxl"), str(f), str(back), "--quiet"], check=True)
    a, b = (imagecodecs.png_decode(p.read_bytes()) for p in (src / name, back))
    return a.shape == b.shape and a.dtype == b.dtype and bool((a == b).all())


@pytest.mark.parametrize("tool", TOOLS)
@pytest.mark.parametrize("name", ["rgb16", "rgb8", "grey16", "alpha16", "icc16", "tiny8"])
def test_what_comes_back_whole_is_called_lossless(src, tool, name):
    for effort in ("1", "3", "7", "9")[:4 if name == "icc16" else 3]:             # each packs its trees in another way
        f = make(src, tool, f"{name}.png", "-d", "0", "-e", effort)
        assert word(f) == "lossless", (effort, jxlhead.why_not(common._codestream_head(f, jxlhead.READ)))
        assert comes_back(src, f"{name}.png", f)
    assert word(make(src, tool, f"{name}.png", "-d", "0", "--container=1")) == "lossless"


@pytest.mark.parametrize("tool", TOOLS)
def test_xyb_is_lossy_whatever_the_distance_and_the_mode(src, tool):
    for name, *o in (("icc16.png", "-d", "0.05"), ("rgb8.png", "-d", "1"), ("rgb8.png", "-d", "1", "-m", "1"), ("grey16.png", "-d", "1"), ("alpha16.png", "-d", "1"), ("float.pfm", "-d", "1"),
                     ("photo.jpg", "-j", "0", "-d", "1")):
        assert word(make(src, tool, name, *o)) == "lossy", (name, o)


@pytest.mark.parametrize("tool", TOOLS)
def test_a_float_and_the_pixels_of_a_jpeg(src, tool):
    assert word(make(src, tool, "float.pfm", "-d", "0")) == "lossless"
    assert word(make(src, tool, "photo.jpg", "-j", "0", "-d", "0")) == "lossless"


@pytest.mark.parametrize("tool", TOOLS)
def test_not_xyb_is_not_yet_lossless(src, tool):
    """jxlinfo says "(possibly) lossless" of every one of these. Nothing is said here, and none of them comes back whole."""
    assert word(make(src, tool, "photo.jpg")) == "JPEG"
    f = make(src, tool, "photo.jpg", "--allow_jpeg_reconstruction=0")             # packed, and what gives the JPEG back thrown away
    assert common._header_fields(f)["xyb"] is False and word(f) == ""
    (src / "rgb.jpg").write_bytes(imagecodecs.jpeg8_encode(imagecodecs.png_decode((src / "rgb8.png").read_bytes()), level=90, colorspace="RGB", outcolorspace="RGB"))
    f = make(src, tool, "rgb.jpg", "--allow_jpeg_reconstruction=0")               # a JPEG that is not YCbCr: only its frame is VarDCT
    assert common._header_fields(f)["xyb"] is False and jxlhead.why_not(common._codestream_head(f, jxlhead.READ)) == "VarDCT" and word(f) == ""
    for name, *o in (("part8.png", "--modular_lossy_palette", "--modular_palette_colors=0"), ("part8.png", "--modular_lossy_palette"), ("part8.png", "-e", "3", "--modular_lossy_palette"),      # (slow: a small picture, of two tiles)
                     ("rgb8.png", "--resampling=2"), ("alpha16.png", "--ec_resampling=2"), ("rgb8.png", "--gaborish=1", "--epf=2"), ("rgb8.png", "--gaborish=1", "--epf=0"), ("rgb8.png", "--gaborish=0", "--epf=1"), ("rgb16.png", "--photon_noise_iso=6400")):
        f = make(src, tool, name, "-d", "0", *o)
        assert common._header_fields(f)["xyb"] is False and word(f) == "", o
        assert not comes_back(src, name, f), o


def test_divided_values_are_not_lossless(monkeypatch):
    """No cjxl writes them without XYB, but the format can: a quantiser in the tree."""
    class Made:
        lz = by_prefix = None

        def __init__(self, b, contexts, read=True):
            self.left = iter(leaf) if read else None

        def nothing_but_0(self, context):
            return False                                                          # its distribution does not say so: it is read

        def next(self, context):
            return next(self.left)

        def over(self):
            pass
    monkeypatch.setattr(jxlhead, "Numbers", Made)
    for leaf, sure in (([0, 5, 0, 0, 0], True), ([0, 5, 0, 1, 0], False), ([0, 5, 0, 0, 3], False), ([2, 9, 0, 5, 0, 0, 0, 0, 5, 0, 0, 0], True), ([2, 9, 0, 5, 0, 0, 0, 0, 5, 0, 2, 0], False)):
        try:
            jxlhead._tree(jxlhead.Bits(b""), True)
            assert sure, leaf
        except jxlhead.Unsure as e:
            assert not sure and "divided" in str(e)


@pytest.mark.parametrize("tool", TOOLS)
def test_the_quick_way_through_a_tree_is_the_slow_one(src, tool, monkeypatch):
    """The same number of leaves, the same place behind it and the same check at the end; and the beginning alone says what the walk finds."""
    seen, walk, real = [], jxlhead._walk, jxlhead._tree

    def both(s):
        slow = types.SimpleNamespace(**vars(s))
        slow = jxlhead.Numbers.__new__(jxlhead.Numbers)
        vars(slow).update(vars(s), b=jxlhead.Bits(s.b.data, s.b.pos), before=[], copy=0, at=0)
        left, leaves = 1, 0
        while left:
            left -= 1
            if slow.next(1):
                slow.next(0)
                left += 2
            else:
                leaves += 1
                assert [slow.next(k) for k in (2, 3, 4, 5)][2:] == [0, 0]
        n = walk(s)
        assert (n, s.b.pos, s.state) == (leaves, slow.b.pos, slow.state) and s.state == 0x130000
        seen.append(n)
        return n
    monkeypatch.setattr(jxlhead, "_walk", both)
    monkeypatch.setattr(jxlhead, "_tree", lambda b, onward: real(b, True) if onward else real(jxlhead.Bits(b.data, b.pos), True))      # a tile's own tree is walked here too
    for name in ("rgb16", "alpha16", "icc16", "grey16", "tiny8"):
        for effort in ("3", "7"):
            f = make(src, tool, f"{name}.png", "-d", "0", "-e", effort)
            assert jxlhead.stored(common._codestream_head(f, jxlhead.READ)) == "lossless"
    assert len(seen) >= 4 and max(seen) > 100


SCANS = {"scan": ("scan", False), "final": ("scan", False), "ir": ("scan", False), "bare": ("scan", True), "bare8": ("scan", True), "camera": ("", False), "c1": ("", False), "c1_8": ("8bit", False)}


@pytest.fixture(scope="module")
def tiffs(tmp_path_factory):
    """By the signs the encoder goes by: a scanner's program, an infrared channel, nothing at all, a camera's thumbnail."""
    import tifffile
    d, a = tmp_path_factory.mktemp("tiffs"), np.full((60, 80, 3), 9000, np.uint16)
    small, save = (a >> 8).astype(np.uint8), lambda n, x, sw, **k: tifffile.imwrite(d / f"{n}.tif", x, photometric="rgb", software=sw, metadata=None, **k)
    save("scan", a, "SilverFast 8")
    save("final", small, "SilverFast 8", iccprofile=WIDE)
    save("ir", np.dstack([a, a[..., 0]]), "Capture One", extrasamples=["unspecified"])
    save("bare", a, False)
    save("bare8", small, False, iccprofile=WIDE)
    save("c1", a, "Capture One", iccprofile=WIDE)
    save("c1_8", small, "Capture One", iccprofile=WIDE)
    with tifffile.TiffWriter(d / "camera.tif") as w:
        w.write(a, photometric="rgb", software=False, metadata=None)
        w.write(np.zeros((120, 160, 3), np.uint8), photometric="rgb", software=False, metadata=None)
    return d


@pytest.mark.parametrize("settings", [{}, {"SCAN_DISTANCE": 0.1}, {"SCAN_DISTANCE": None}, {"SCAN_SCOPE": "raw"}])
def test_what_the_encoder_takes_for_a_scan_and_what_it_gives_it(tiffs, tmp_path, settings):
    """The settings file of the user's own jxl-photo reaches the encoder that Convert starts, and this question too."""
    import json
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({"jxl_tiff_encoder": settings}), "utf-8")
    p = subprocess.run([sys.executable, str(ROOT / "gui" / "probe.py"), str(ROOT)], input="".join(json.dumps(q) + "\n" for q in ({"op": "kinds", "files": [str(tiffs / f"{n}.tif") for n in SCANS]}, {"op": "about"})),
                       capture_output=True, text=True, env={**paths.child_env(), "JXLPHOTO_SETTINGS": str(f)})
    got, about = map(json.loads, p.stdout.splitlines())
    want = dict(SCANS)
    if "SCAN_DISTANCE" in settings and settings["SCAN_DISTANCE"] is None:         # like every other TIFF; those of 8 bits too, for a scan is never given what 8 bits get
        want |= {n: ("", False) for n, (k, _) in SCANS.items() if k == "scan"}
    if settings.get("SCAN_SCOPE") == "raw":
        want |= {"final": ("", False), "bare8": ("", False)}
    assert dict(zip(SCANS, zip(got["kinds"], got["guess"]))) == want
    assert got["scan_distance"] == about["scan_distance"] == settings.get("SCAN_DISTANCE", 0)


@pytest.mark.skipif(not paths.tool("exiftool"), reason="needs exiftool")
def test_the_encoder_does_what_the_sentences_say(tiffs, tmp_path, monkeypatch):
    """Converted as Convert does it, with the distance chosen there: a scan goes its own way, a guessed one too, the others follow."""
    import json
    f = tmp_path / "settings.json"
    monkeypatch.setenv("JXLPHOTO_SETTINGS", str(f))
    for own, chosen, scan, other in (({}, 0.3, "lossless", "lossy"), ({"SCAN_DISTANCE": 0.1}, 0, "lossy", "lossless")):
        f.write_text(json.dumps({"jxl_tiff_encoder": own}), "utf-8")
        d = tmp_path / str(chosen)
        d.mkdir()
        s = engine.Serve(engine.ENCODER, engine.encoder_opts(chosen, 3))
        try:
            for n in ("scan", "bare", "c1"):
                assert not s.job(tiffs / f"{n}.tif", d)["exit"]
        finally:
            s.close()
        assert [word(d / f"{n}.jxl") for n in ("scan", "bare", "c1")] == [scan, scan, other]


def test_each_photo_knows_it_and_the_estimate_goes_by_it(tiffs, monkeypatch):
    from gui import compare
    real = engine.Probe.ask
    for at in (0, 0.1, None):
        monkeypatch.setattr(engine.Probe, "ask", lambda self, **q: {**real(self, **q), **({"scan_distance": at} if q["op"] == "kinds" else {})})
        c = library.Collection([str(tiffs)], lambda c: None)
        until(lambda: c.done)
        i = {x.name[:-4]: x for x in c.items}
        assert {n: (i[n].treat, i[n].guess) for n in SCANS} == SCANS
        assert {i[n].scan_d for n, (k, _) in SCANS.items() if k == "scan"} == {at} and i["c1"].scan_d is None
        assert all(x["guess"] == i[x["name"][:-4]].guess and x["scan_d"] == i[x["name"][:-4]].scan_d for x in c.public()["items"])
        assert [compare.Estimator._distance(i[n], 0.5) for n in ("scan", "bare", "c1")] == [0.5 if at is None else at] * 2 + [0.5]
        assert compare.Estimator._distance(i["scan"], 0.5, copies=True) == 0.5
        p = convert.Plan(list(c.items), "masters", {"d": 0.05}, str(tiffs / "out"))
        assert p.public()["scans"] == {"n": 5, "guess": True, "d": at, "chosen": False}
        assert convert.Plan([i["scan"], i["c1"]], "masters", {"d": 0.05}, str(tiffs / "out")).public()["scans"] == {"n": 1, "guess": False, "d": at, "chosen": False}
        c.stop()


def test_without_an_answer_nothing_is_said(tiffs, monkeypatch):
    real = engine.Probe.ask

    def ask(self, **q):
        if q["op"] == "kinds":
            raise RuntimeError("the probe ended")
        return real(self, **q)
    monkeypatch.setattr(engine.Probe, "ask", ask)
    c = library.Collection([str(tiffs)], lambda c: None)
    until(lambda: c.done)
    assert {(i.treat, i.guess, i.scan_d) for i in c.items} == {("", False, None)}
    c.stop()


def test_a_damaged_or_strange_file_ends_soon_and_in_silence(src):
    f = make(src, NEW, "icc16.png", "-d", "0", "-e", "7")
    data, r, most, why = common._codestream_head(f, jxlhead.READ), random.Random(1), 0, set()
    assert jxlhead.stored(data) == "lossless"
    for n in range(160):
        b = bytearray(data)
        b[r.randrange(2, 3000)] ^= 1 << r.randrange(8)
        t = time.perf_counter()
        why.add(jxlhead.why_not(bytes(b) if n % 2 else data[:r.randrange(3000)]))
        most = max(most, time.perf_counter() - t)
    assert most < 1.5
    assert "the check at the end" in why                                          # a profile that reads to its end and is wrong all the same
    assert jxlhead.stored(b"") == jxlhead.stored(b"\xff\x0a") == jxlhead.stored(b"II*\0") == ""
    for cut in range(2, 1200, 7):
        assert jxlhead.stored(data[:cut]) == ""


def test_a_profile_is_read_once(src):
    jxlhead._profiles.clear()
    data = [common._codestream_head(make(src, NEW, "icc16.png", "-d", "0", "-e", e, to=f"p{e}.jxl"), jxlhead.READ) for e in ("3", "7")]
    assert [jxlhead.stored(d) for d in data] == ["lossless"] * 2
    assert sum(map(len, jxlhead._profiles.values())) == 1


def test_one_visit_of_each_file_and_a_second_only_where_the_header_is_not_enough(src, tmp_path):
    """In a process of its own: every open of the questions is counted."""
    files = [make(src, NEW, "icc16.png", "-d", "0", to="a.jxl"), make(src, NEW, "icc16.png", "-d", "1", to="b.jxl"), make(src, NEW, "photo.jpg", to="c.jxl"), src / "rgb8.png", src / "not there.jxl"]
    child = ("import sys, json\nsys.argv = ['probe.py', %r]\nsys.path.insert(0, %r)\nopens = []\nsys.addaudithook(lambda w, a: opens.append(str(a[0])) if w == 'open' and str(a[0]).startswith(%r) else None)\n"
             "import runpy\ntry:\n    runpy.run_path(%r, run_name='__main__')\nfinally:\n    print(json.dumps(opens), file=sys.stderr)") % (str(ROOT), str(ROOT / "gui"), str(src), str(ROOT / "gui" / "probe.py"))
    import json
    p = subprocess.run([sys.executable, "-c", child], input=json.dumps({"op": "jpegs", "files": [str(f) for f in files]}) + "\n" + json.dumps({"op": "words", "files": [str(files[0])], "was": [[os.stat(files[0]).st_size, os.stat(files[0]).st_mtime_ns]], "within": 1}) + "\n", capture_output=True, text=True, env=paths.child_env())
    first, then = map(json.loads, p.stdout.splitlines())
    assert first == {"kinds": ["pixels", "pixels", "jpeg", "pixels", "unread"], "stored": ["", "lossy", "", "", ""], "look": [True, False, False, False, False],
                     "colours": [[None, False], ["ProPhoto, gamma 2.2", False], ["sRGB", False], ["?", False], ["?", False]], "says": [[], [], ["jpeg"], [], []]}
    assert then == {"words": [["lossless", 16]]}
    assert json.loads(p.stderr.strip().splitlines()[-1]) == [str(f) for f in files + files[:1]]


def test_the_folder_knows_it(src, tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    for n, name, *o in ((0, "icc16.png", "-d", "0"), (1, "rgb8.png", "-d", "1"), (2, "photo.jpg")):
        make(src, NEW, name, *o, to=f"{n}.jxl").replace(d / f"{n}.jxl")
    c = library.Collection([str(d)], lambda c: None)
    until(lambda: c.done and not c.wording)
    assert facts(c) == [("pixels", "lossless", 16), ("pixels", "lossy", 0), ("jpeg", "", 0)]
    c.stop()


# --- two passes over a folder: what Convert needs first, the words after it ------------------------------------------

def until(f, seconds=60):
    end = time.monotonic() + seconds
    while not f():
        assert time.monotonic() < end
        time.sleep(0.005)


def facts(c):
    return [(i["treat"], i["stored"], i["bits"]) for i in c.public()["items"]]


@pytest.fixture
def gate(monkeypatch):
    """The second pass stands still until it is let go; its own process, as it is."""
    g, real = types.SimpleNamespace(go=threading.Event(), asked=threading.Event()), engine.Probe.ask

    def ask(self, **q):
        if q["op"] == "words":
            g.asked.set()
            g.go.wait(60)
        return real(self, **q)
    monkeypatch.setattr(engine.Probe, "ask", ask)
    yield g
    g.go.set()


@pytest.fixture
def folder(src, tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    for n, name, *o in ((0, "rgb16.png", "-d", "0"), (1, "rgb8.png", "-d", "1"), (2, "photo.jpg"), (3, "rgb8.png", "-d", "0"), (4, "grey16.png", "-d", "0")):
        make(src, NEW, name, *o, to=f"{n}.jxl").replace(d / f"{n}.jxl")
    return d


def test_what_convert_needs_does_not_wait_for_the_words(folder, gate):
    news, words = [], []
    c = library.Collection([str(folder)], lambda c: news.append((c.done, facts(c))), lambda c, w: words.append(w))
    until(gate.asked.is_set)
    assert c.done and c.wording and not words
    # Not known yet is as "not sure": no word and no bits; never the header's.
    assert news[-1] == (True, facts(c)) and facts(c) == [("pixels", "", 0), ("pixels", "lossy", 0), ("jpeg", "", 0), ("pixels", "", 0), ("pixels", "", 0)]
    p = convert.Plan(c.items, "jpeg", {}, str(folder / "out"))
    assert not p.reading and [i.name for i, _, _ in p.todo] == ["2.jxl"]
    # Nobody else waits: another question is answered while that pass stands still.
    t = time.monotonic()
    assert engine.probe.ask(op="jpegs", files=[c.items[2].path])["kinds"] == ["jpeg"]
    assert time.monotonic() - t < 5 and not gate.go.is_set()
    n = len(news)
    gate.go.set()
    until(lambda: not c.wording)
    assert facts(c) == [("pixels", "lossless", 16), ("pixels", "lossy", 0), ("jpeg", "", 0), ("pixels", "lossless", 8), ("pixels", "lossless", 16)]
    assert len(news) == n                                                         # (all of the news would draw Convert anew each time)
    assert words[-1] == {i.id: [i.stored, i.bits, None, i.colour, i.grey] for i in c.items}      # the last one says all there are
    c.stop()


def test_a_file_that_is_another_one_by_then_gets_no_word_of_the_old_one(folder, gate, src):
    c = library.Collection([str(folder)], lambda c: None)
    until(gate.asked.is_set)
    old = list(c.items)
    (folder / "0.jxl").write_bytes(make(src, NEW, "grey16.png", "-d", "0", "-e", "1").read_bytes())      # saved again
    (folder / "3.jxl").unlink()
    gate.go.set()
    until(lambda: not c.wording)
    assert [(i.stored, i.bits) for i in old] == [("", 0), ("lossy", 0), ("", 0), ("", 0), ("lossless", 16)]
    assert c.again(c.items) == (1, 1)
    until(lambda: c.done and not c.wording)
    assert [(i.name, i.stored, i.bits) for i in c.items] == [("0.jxl", "lossless", 16), ("1.jxl", "lossy", 0), ("2.jxl", "", 0), ("4.jxl", "lossless", 16)]
    assert old[0] not in c.items and (old[0].stored, old[0].bits) == ("", 0)
    c.stop()


def test_saved_again_while_the_words_are_looked_for(folder, gate, src):
    """The new file joins the pass that is on: one of them at a time, and all get their word."""
    words = []
    c = library.Collection([str(folder)], lambda c: None, lambda c, w: words.append(w))
    until(gate.asked.is_set)
    (folder / "0.jxl").write_bytes(make(src, NEW, "rgb8.png", "-d", "0", "-e", "1").read_bytes())
    assert c.again(c.items) == (1, 0)
    until(lambda: c.done)
    assert sum(t.name == "words" for t in threading.enumerate()) == 1
    gate.go.set()
    until(lambda: not c.wording)
    assert [i.stored for i in c.items] == ["lossless", "lossy", "", "lossless", "lossless"] and c.items[0].bits == 8
    assert set(words[-1]) == {i.id for i in c.items}
    c.stop()


def test_a_file_changed_while_it_is_read(src, tmp_path):
    f = tmp_path / "a.jxl"
    f.write_bytes(make(src, NEW, "rgb8.png", "-d", "0").read_bytes())
    assert second(f) == ["lossless", 8]
    s = os.stat(f)
    for was in ([s.st_size + 1, s.st_mtime_ns], [s.st_size, s.st_mtime_ns - 100]):
        r = engine.probe.ask(op="words", files=[str(f), str(tmp_path / "gone.jxl")], was=[was, was], within=1)
        assert r == {"words": [["", 0], ["", 0]]}
        assert engine.probe.ask(op="jpegs", files=[str(f)], was=[was])["look"] == [False]


@pytest.fixture(scope="module")
def slow(src, tmp_path_factory):
    """A folder that takes some seconds."""
    d, f = tmp_path_factory.mktemp("slow"), make(src, NEW, "alpha16.png", "-d", "0", "-g", "3")
    b, head = f.read_bytes(), common._codestream_head(f, jxlhead.READ)
    t = time.perf_counter()
    assert jxlhead.stored(head) == "lossless"
    for n in range(min(2500, int(5 / (time.perf_counter() - t)))):
        (d / f"{n:04}.jxl").write_bytes(b)
    return d


def test_the_words_come_steadily_and_nobody_waits_for_them(slow):
    at, waits = [], []
    c = library.Collection([str(slow)], lambda c: None, lambda c, w: at.append(time.monotonic()))
    until(lambda: c.done)
    engine.probe.ask(op="lanes", n=1, task="masters", pixels=1000, d=0, e=1, small=0)
    until(lambda: at)
    while c.wording:
        t = time.monotonic()
        engine.probe.ask(op="lanes", n=1, task="masters", pixels=1000, d=0, e=1, small=0)
        waits.append(time.monotonic() - t)
        time.sleep(0.02)
    assert len(at) >= 4 and max(b - a for a, b in zip(at, at[1:])) < 2
    assert max(waits) < 0.4, max(waits)
    assert {i.stored for i in c.items} == {"lossless"}
    c.stop()


def test_a_folder_that_is_left_ends_its_pass_at_once(slow):
    c = library.Collection([str(slow)], lambda c: None, lambda c, w: got.append(1))
    got = []
    until(lambda: got)
    child, t = c._worder.child, time.monotonic()
    c.stop()
    until(lambda: not c.wording and child.p.poll() is not None, 5)
    assert time.monotonic() - t < 1
    n = len(got)
    time.sleep(0.8)
    assert len(got) <= n + 1 and "" in {i.stored for i in c.items} and not [x for x in threading.enumerate() if x.name == "words"]


# --- the distance of a lossy one: only what is proven ------------------------------------------------------------------

def tags(f, *args):
    p = subprocess.run([paths.tool("exiftool"), "-overwrite_original", *args, str(f)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


def made(f):
    s = os.stat(f)
    return engine.probe.ask(op="made", file=str(f), was=[s.st_size, s.st_mtime_ns])["made"]


@pytest.fixture(scope="module")
def noted(tmp_path_factory):
    """{name: (file, what may be said)}: by jxl-photo's own scripts, by other programs, and changed since."""
    import shutil
    import tifffile
    d, out = tmp_path_factory.mktemp("noted"), {}
    r, (y, x) = np.random.default_rng(3), np.mgrid[0:200, 0:300]
    a = np.clip(np.stack([x * 120, y * 160, (x + y) * 76], -1) + r.normal(0, 900, (200, 300, 3)), 0, 65535).astype(np.uint16)
    tifffile.imwrite(d / "master.tif", a, photometric="rgb", software="Capture One")
    s = engine.Serve(engine.ENCODER, engine.encoder_opts(0.1, 3))
    try:
        assert not s.job(d / "master.tif", d)["exit"]
    finally:
        s.close()
    m = d / "master.jxl"
    out["master"] = m, [0.1, 1]
    subprocess.run(engine.recompress_cmd(m, d / "again", 0.7, 3, as_asked=True), check=True, capture_output=True, env=paths.child_env())
    out["again"] = d / "again" / "master.jxl", [0.7, 2]

    def copy(name, says, *args, of=m):
        f = d / f"{name}.jxl"
        shutil.copy2(of, f)
        if args:
            tags(f, *args)
        out[name] = f, says
        return f
    copy("rated", [0.1, 1], "-XMP:Rating=4")
    # Another program: every tag is kept, and the note is a lie.
    subprocess.run([paths.tool("djxl"), str(m), str(d / "back.png"), "--quiet"], check=True)
    for name, says, *o in (("elsewhere_packed", None), ("elsewhere", "?", "--compress_boxes=0")):      # cjxl packs what it is given, if it may
        f = d / f"{name}.jxl"
        subprocess.run([paths.tool("cjxl"), str(d / "back.png"), str(f), "-d", "2", "-e", "3", "--container=1", "--quiet", *o], check=True)
        tags(f, "-tagsfromfile", str(m), "-xmp", "-exif")
        out[name] = f, says
    # ... and its picture in the very layout of ours: only the integrity record tells.
    (d / "pixels.png").write_bytes(imagecodecs.png_encode(a))
    subprocess.run([paths.tool("cjxl"), str(d / "pixels.png"), str(d / "bare.jxl"), "-d", "2", "-e", "3", "--quiet"], check=True)
    bare = (d / "bare.jxl").read_bytes()
    assert bare[:2] == b"\xff\x0a"
    (d / "elsewhere_same_layout.jxl").write_bytes(boxed(m, lambda boxes: [(k, bare if k == b"jxlc" else p) for k, p in boxes]))
    out["elsewhere_same_layout"] = d / "elsewhere_same_layout.jxl", "?"
    f = d / "nobodys.jxl"
    (d / "plain.png").write_bytes(imagecodecs.png_encode(a))                      # (back.png brings our notes along)
    subprocess.run([paths.tool("cjxl"), str(d / "plain.png"), str(f), "-d", "2", "-e", "3", "--quiet"], check=True)
    out["nobodys"] = f, None
    token = common._codesum_token(m)
    f = copy("before_2.31.1", "?")
    data = f.read_bytes()
    assert data.count(token.encode()) == 1
    f.write_bytes(data.replace(token.encode(), b"another-note" + b"-" * (len(token) - 12)))
    copy("older_note", "?", "-XMP:all=", "-EXIF:Software=Capture One | gen=1 | cjxl d=0.5 e=7")
    copy("a_caption", None, "-XMP:all=", "-EXIF:Software=cjxl d=1 e=7 was my export setting")
    copy("later_entry_without_a_note", "?", "-XMP-xmpMM:History+={Action=converted,Parameters=jxl_tiff_encoder: from image/tiff to image/jxl}")
    # A JPEG made into pixels: its own loss counts, as in Compare.
    (d / "p.jpg").write_bytes(imagecodecs.jpeg8_encode(np.ascontiguousarray((a >> 8).astype(np.uint8)), level=90))
    s = engine.Serve(engine.TRANSCODER, engine.pixels_to_jxl_opts(1, 3))
    try:
        assert not s.job(d / "p.jpg", d)["exit"]
    finally:
        s.close()
    out["from_jpeg"] = d / "p.jxl", [1, 2]
    f = d / "jpeg_inside.jxl"
    subprocess.run([paths.tool("cjxl"), str(d / "p.jpg"), str(f), "--quiet"], check=True)
    tags(f, "-tagsfromfile", str(m), "-xmp")
    out["jpeg_inside"] = f, None
    pack = lambda k0: lambda boxes: [(b"brob", k + imagecodecs.brotli_encode(p)) if k == k0 else (k, p) for k, p in boxes]
    last = lambda boxes: [x for x in boxes if x[0] != b"xml "] + [x for x in boxes if x[0] == b"xml "]
    for name, change in (("packed", pack(b"xml ")), ("packed_exif", pack(b"Exif")), ("no_xml", lambda b: [(k, p.replace(b"</rdf:RDF>", b"</rdf:XXX>")) for k, p in b])):
        (d / f"{name}.jxl").write_bytes(boxed(m, change))
        out[name] = d / f"{name}.jxl", None
    (d / "behind.jxl").write_bytes(boxed(m, last))                                # where jxl-photo never puts it, and other programs do
    out["behind"] = d / "behind.jxl", "?"
    (d / "cut.jxl").write_bytes(m.read_bytes()[:-20])
    out["cut"] = d / "cut.jxl", None
    b = bytearray(m.read_bytes())
    b[-20] ^= 4
    (d / "one_bit.jxl").write_bytes(b)
    out["one_bit"] = d / "one_bit.jxl", "?"
    return out


@pytest.mark.skipif(not paths.tool("exiftool"), reason="needs exiftool")
def test_only_a_proven_distance_is_said(noted):
    assert {n: made(f) for n, (f, _) in noted.items()} == {n: says for n, (_, says) in noted.items()}


@pytest.mark.skipif(not paths.tool("exiftool"), reason="needs exiftool")
def test_the_note_is_read_as_the_scripts_read_it(noted):
    """Theirs is ExifTool's reading (the card in Compare); this one is Python's."""
    import json
    # With a settings file of the user's, which the scripts read when they are loaded: not in the middle of a photo.
    f = noted["master"][0].parent / "settings.json"
    f.write_text(json.dumps({"jxl_recompressor": {}, "jxl_tiff_encoder": {"SCAN_DISTANCE": 0.1}}), "utf-8")
    m = noted["again"][0]
    p = subprocess.run([sys.executable, str(ROOT / "gui" / "probe.py"), str(ROOT), "words"], input=json.dumps({"op": "made", "file": str(m), "was": [os.stat(m).st_size, os.stat(m).st_mtime_ns]}) + "\n",
                       capture_output=True, text=True, env={**paths.child_env(), "JXLPHOTO_SETTINGS": str(f)})
    assert json.loads(p.stdout) == {"made": [0.7, 2]} and not p.stderr, p.stderr
    for n in ("master", "again", "rated", "from_jpeg"):
        w = engine.probe.ask(op="what", file=str(noted[n][0]))
        assert made(noted[n][0]) == [w["distance"], w["generations"] + w["before"]], n
    # ... and the note alone would have said it of the one that another program compressed.
    assert engine.probe.ask(op="what", file=str(noted["elsewhere"][0]))["distance"] == 0.1


@pytest.mark.skipif(not paths.tool("exiftool"), reason="needs exiftool")
def test_the_card_knows_whether_the_picture_is_the_one_its_notes_speak_of(noted):
    """What Compare tells of a JXL comes with the scripts' own check of the integrity record."""
    said = {n: engine.probe.ask(op="what", file=str(f)) for n, (f, _) in noted.items()}
    want = {"master": "ok", "again": "ok", "rated": "ok", "from_jpeg": "ok", "elsewhere": "bad", "elsewhere_packed": "bad", "elsewhere_same_layout": "bad", "one_bit": "bad", "before_2.31.1": "none", "older_note": "none", "nobodys": "none", "jpeg_inside": "none", "cut": "unread"}
    assert {n: said[n]["state"] for n in want} == want
    assert said["elsewhere_same_layout"]["distance"] == said["before_2.31.1"]["distance"] == 0.1 and said["nobodys"]["distance"] is None and said["jpeg_inside"]["jpeg"]


@pytest.mark.skipif(not paths.tool("exiftool"), reason="needs exiftool")
def test_the_proof_is_looked_for_when_the_picture_was_made_and_never_before(noted, tmp_path, monkeypatch):
    import shutil
    asked, real, words = [], engine.Probe.ask, []

    def ask(self, **q):
        asked.append((q["op"], q.get("file")))
        return real(self, **q)
    monkeypatch.setattr(engine.Probe, "ask", ask)
    d = tmp_path / "in"
    d.mkdir()
    for n in ("master", "again", "elsewhere", "jpeg_inside", "nobodys"):
        shutil.copy2(noted[n][0], d / f"{n}.jxl")
    c = library.Collection([str(d)], lambda c: None, lambda c, w: words.append(w))
    until(lambda: c.done and not c.wording)
    i = {x.name[:-4]: x for x in c.items}
    assert "made" not in {op for op, _ in asked} and {x.made for x in c.items} == {None}
    for x in i.values():
        assert x.thumb()
        c.looked(x)
        c.looked(x)                                                               # asked again: not looked for again
    until(lambda: not c.wording)
    assert {n: x.made for n, x in i.items()} == {"master": [0.1, 1], "again": [0.7, 2], "elsewhere": "?", "jpeg_inside": None, "nobodys": None}
    assert sorted(f for op, f in asked if op == "made") == sorted(i[n].path for n in ("master", "again", "elsewhere", "nobodys"))
    told = {k: v for w in words for k, v in w.items()}
    assert told[i["again"].id][:3] == ["lossy", 0, [0.7, 2]] and {x["name"]: x["made"] for x in c.public()["items"]}["master.jxl"] == [0.1, 1]
    # Another file under the name by then: no word of the old one. And the new one is looked at anew.
    shutil.copy2(noted["again"][0], d / "master.jxl")
    os.utime(d / "master.jxl")
    old = i["master"]
    old.made, old._proven = None, False
    c.looked(old)
    until(lambda: not c.wording)
    assert old.made is None
    c.again(c.items)
    until(lambda: c.done and not c.wording)
    new = next(x for x in c.items if x.name == "master.jxl")
    assert new.made is None and new.thumb()
    c.looked(new)
    until(lambda: not c.wording)
    assert new.made == [0.7, 2]
    c.stop()


@pytest.mark.skipif(not paths.tool("exiftool"), reason="needs exiftool")
def test_a_picture_that_was_quicker_than_the_first_pass(noted, tmp_path, monkeypatch):
    import shutil
    go, real = threading.Event(), engine.Probe.ask

    def ask(self, **q):
        if q["op"] == "jpegs":
            go.wait(60)
        return real(self, **q)
    monkeypatch.setattr(engine.Probe, "ask", ask)
    shutil.copy2(noted["master"][0], tmp_path / "a.jxl")
    c = library.Collection([str(tmp_path / "a.jxl")], lambda c: None)
    until(lambda: c.items and c.items[0].w)
    assert c.items[0].thumb()
    c.looked(c.items[0])                                                          # not known to be lossy yet: nothing is asked, and it is not forgotten
    go.set()
    until(lambda: c.done and not c.wording)
    assert c.items[0].made == [0.1, 1]
    c.stop()


# --- the bits: a master of an 8-bit TIFF holds 16 -------------------------------------------------------------------

@pytest.fixture(scope="module")
def masters(tmp_path_factory):
    """By jxl-photo's own encoder: {8: a JXL, 16: a JXL}."""
    import tifffile
    d = tmp_path_factory.mktemp("masters")
    y, x = np.mgrid[0:200, 0:300]
    a = np.stack([x * 120, y * 160, (x + y) * 76], -1).astype(np.uint16)
    out = {}
    for n, v in ((8, (a >> 8).astype(np.uint8)), (16, a)):
        tifffile.imwrite(d / f"{n}.tif", v, photometric="rgb", software="Capture One")
        s = engine.Serve(engine.ENCODER, engine.encoder_opts(0, 3))
        try:
            assert not s.job(d / f"{n}.tif", d)["exit"]
        finally:
            s.close()
        out[n] = d / f"{n}.jxl"
    return out


def bits(f):
    word, n = second(f)
    assert word == "lossless"
    return n


@pytest.mark.skipif(not paths.tool("exiftool"), reason="needs exiftool")
def test_the_bits_are_those_of_the_photo_and_not_of_the_box_it_lies_in(masters):
    assert [common._header_fields(f)["bits"] for f in masters.values()] == [16, 16]          # the trap
    assert {n: bits(f) for n, f in masters.items()} == {8: 8, 16: 16}


def boxed(f, change):
    """The same JXL with other boxes: change([(kind, payload)]) -> the same."""
    b = f.read_bytes()
    with open(f, "rb") as t:
        boxes = [(k, b[at + h:at + size]) for k, at, h, size in common._jxl_boxes(t, len(b))]
    return b"".join((len(p) + 8).to_bytes(4, "big") + k + p for k, p in change(boxes))


@pytest.mark.skipif(not paths.tool("exiftool"), reason="needs exiftool")
def test_a_mark_that_cannot_be_read_is_no_sixteen(masters, tmp_path):
    f = tmp_path / "x.jxl"
    each = lambda g: lambda boxes: [g(k, p) for k, p in boxes]
    word = lambda a, b: each(lambda k, p: (k, p.replace(a, b)))
    pack = lambda *kinds: each(lambda k, p: (b"brob", k + imagecodecs.brotli_encode(p)) if k in kinds else (k, p))
    last = lambda boxes: [x for x in boxes if x[0] != b"xml "] + [x for x in boxes if x[0] == b"xml "]
    without = lambda *kinds: lambda boxes: [x for x in boxes if x[0] not in kinds]
    for why, change, eight, sixteen in (
            ("as it is", lambda b: b, 8, 16), ("packed", pack(b"xml "), 0, 0), ("behind the picture", last, 0, 0), ("not XML", word(b"</rdf:RDF>", b"</rdf:XXX>"), 0, 0),
            ("no depth, other marks", word(b"jxlphoto-depth:", b"jxlphoto-dep__:"), 0, 0), ("nonsense", word(b"jxlphoto-depth:", b"jxlphoto-depth:x"[:15] + b" "), 0, 0),
            ("no XMP, the record in the EXIF packed", lambda b: pack(b"Exif")(without(b"xml ")(b)), 0, 0)):
        for n, want in ((8, eight), (16, sixteen)):
            f.write_bytes(boxed(masters[n], change))
            assert bits(f) == want, (why, n)
    f.write_bytes(boxed(masters[16], without(b"xml ", b"Exif")))                   # nobody's marks, and none can be there
    assert bits(f) == 16
    f.write_bytes(masters[8].read_bytes()[:-3])                                    # the last box is cut
    assert bits(f) == 0


def test_a_file_of_another_program_has_the_bits_of_its_header(src):
    for name, n in (("rgb16.png", 16), ("rgb8.png", 8), ("grey16.png", 16), ("float.pfm", 32)):
        for container in ("0", "1"):
            assert bits(make(src, NEW, name, "-d", "0", f"--container={container}")) == n, (name, container)
