"""The lighter JXL (gui/convert.py: straight, shrinks): the page of the smaller copies
with another recipe, the whole size, the colours as they are, distance 1.

  the photo                        what is made of it
  a JXL without loss               one at the distance, in its own profile
  a film scan kept without loss    nothing: left alone, and named (never copied whole)
  a JXL at this distance or above  nothing: left alone, and named; made smaller in pixels it is made
  one that would not get smaller   the same file, and it is said
  a JPEG, or a JXL that holds one  one at the distance: one loss more, and it is said
  a TIFF or a PNG                  in one step, straight from it: one loss
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
imagecodecs = pytest.importorskip("imagecodecs")

from gui import convert, engine, imaging as im, library, paths, shell  # noqa: E402
from gui.dev import drive  # noqa: E402
from test_gui_tiff import app, needs, until  # noqa: E402, F401

browser = pytest.mark.skipif(not shell.EdgeShell.find_browser(), reason="needs Edge")
WIDE = imagecodecs.cms_profile("rgb", whitepoint=[0.3457, 0.3585], gamma=2.2, primaries=[0.7347, 0.2653, 0.1596, 0.8404, 0.0366, 0.0001])


def noisy(seed=1, shape=(300, 420, 3)):
    y, x = np.mgrid[0:shape[0], 0:shape[1]]
    a = np.stack([x * 110, y * 150, (x + y) * 70], -1) + np.random.default_rng(seed).normal(0, 700, shape)
    return np.clip(a, 0, 65535).astype(np.uint16)


@pytest.fixture(autouse=True)
def always_four(monkeypatch):
    """How many side by side goes by the memory that is free; the page sends it along, these calls do not."""
    monkeypatch.setattr(convert, "lanes_default", lambda: 4)


@pytest.fixture(scope="module")
def jxls(tmp_path_factory):
    """Masters at 0 and 1, a scan without loss, a packed JPEG."""
    d = tmp_path_factory.mktemp("light")
    (d / "t").mkdir()
    for n, soft in (("photo", "Capture One"), ("scan", "SilverFast 8")):
        tifffile.imwrite(d / "t" / f"{n}.tif", noisy(), photometric="rgb", software=soft, iccprofile=WIDE)
    from PIL import Image
    Image.fromarray((noisy(4) >> 8).astype(np.uint8)).save(d / "t" / "packed.jpg", quality=95)
    out = d / "in"
    for dist, name in ((0, ""), (1, "at1")):
        r = subprocess.run(paths.script_command(engine.ENCODER) + [str(d / "t"), str(d / f"e{dist}"), "--mode", "0", "--distance", str(dist), "--effort", "3"], capture_output=True, env=paths.child_env())
        assert r.returncode == 0
        out.mkdir(exist_ok=True)
        for f in (d / f"e{dist}").glob("*.jxl"):
            if dist == 0 or f.stem == "photo":
                (out / f"{name or f.stem}.jxl").write_bytes(f.read_bytes())
    assert subprocess.run(paths.script_command(engine.TRANSCODER) + [str(d / "t" / "packed.jpg"), str(out), "--force-transcode", "--mode", "0"], capture_output=True, env=paths.child_env()).returncode == 0
    return d


def go(app, folder, kinds, task="light", **opts):  # noqa: F811
    app.open_paths([str(folder)])
    until(lambda: app.col.done and not app.col.wording)
    app.about_known.wait(60)
    q = {"task": task, "kinds": kinds, "opts": {"e": 3, **opts}}
    p = app.call("plan", q)
    app.call("run", {**q, "seen": p["sign"]})
    app.run.wait(120)
    r = app.run.public()
    return p, r, {f.stem: f for f in Path(r["folder"]).glob("*.jxl")}


@needs
def test_lighter_in_its_own_colours(app, jxls, tmp_path):  # noqa: F811
    jxls = Path(shutil.copytree(jxls, tmp_path / "l"))
    before = {f: f.read_bytes() for f in (jxls / "in").iterdir()}
    p, r, made = go(app, jxls / "in", ["jxl"])
    assert Path(r["folder"]).name == "in - Lighter JXL" and p["lossy"] == 2 and p["todo"] == 4
    assert set(made) == {"photo", "packed"} and (r["ok"], r["failed_n"], r["kept_n"]) == (2, 0, 2)
    assert {k["name"]: ("film scan (" in k["why"], "same distance" in k["why"]) for k in r["kept"]} == {"scan.jxl": (True, False), "at1.jxl": (False, True)}
    assert made["photo"].stat().st_size < len(before[jxls / "in" / "photo.jxl"]) / 5
    a, b = im.read_jxl(jxls / "in" / "photo.jxl", paths.tool("djxl")), im.read_jxl(made["photo"], paths.tool("djxl"))
    assert a.a.shape == b.a.shape and im.icc_name(b.icc).startswith("ProPhoto") and abs(a.a.astype(int) - b.a).mean() < 700       # the same numbers, so the same profile
    assert {f: f.read_bytes() for f in (jxls / "in").iterdir()} == before


@needs
@pytest.mark.skipif(not paths.tool("magick"), reason="needs magick")
@pytest.mark.parametrize("task,icc", [("light", "own"), ("phone", "srgb")])
def test_fewer_pixels_are_made_whatever_was_compressed_before(app, jxls, tmp_path, task, icc):  # noqa: F811
    jxls = Path(shutil.copytree(jxls, tmp_path / "l"))
    p, r, made = go(app, jxls / "in", ["jxl"], task, long=320, icc=icc)
    assert set(made) == {"photo", "packed", "at1", "scan"} and r["kept_n"] == 0
    for f in made.values():
        x = im.jxl_facts(f)
        assert max(x["w"], x["h"]) == 320, f


@needs
def test_one_that_would_not_get_smaller_is_the_same_file(app, jxls, tmp_path):  # noqa: F811
    d = tmp_path / "p"
    d.mkdir()
    (d / "at1.jxl").write_bytes((jxls / "in" / "at1.jxl").read_bytes())
    p, r, made = go(app, d, ["jxl"], d=1.05)
    assert r["copied"] == r["ok"] == 1 and made["at1"].read_bytes() == (d / "at1.jxl").read_bytes()


@needs
def test_straight_from_a_tiff_and_a_png(app, jxls, tmp_path, monkeypatch):  # noqa: F811
    d = tmp_path / "p"
    d.mkdir()
    (d / "a.tif").write_bytes((jxls / "t" / "photo.tif").read_bytes())
    (d / "s.tif").write_bytes((jxls / "t" / "scan.tif").read_bytes())
    (d / "b.png").write_bytes(im.make_png(noisy(3), WIDE))
    monkeypatch.setattr(engine, "run_recompressor", lambda *a, **k: pytest.fail("two steps"))
    p, r, made = go(app, d, ["tiff", "png"])
    assert set(made) == {"a", "b", "s"} and p["scans"]["n"] == 1 and p["lossy"] == 0
    s = {n: engine.probe.ask(op="what", file=str(f)) for n, f in made.items()}
    assert s["a"]["distance"] == 1 and s["b"]["distance"] == 1 and s["s"]["distance"] == 0      # (a scan stays without loss, as the encoder has it)


def item(kind, w=4000, h=3000):
    i = library.Item("1", f"E:/x/a.{ {'tiff': 'tif', 'jpeg': 'jpg'}.get(kind, kind)}", "", 1)
    i.w, i.h = w, h
    return i


@pytest.mark.parametrize("task,opts,kind,yes", [
    ("light", {}, "tiff", True), ("light", {}, "jpeg", True), ("light", {}, "jxl", False), ("light", {"long": 2048}, "tiff", False), ("light", {"sharpen": "screen"}, "tiff", False),
    ("light", {"icc": "srgb"}, "tiff", False), ("light", {"format": "jpeg"}, "tiff", False), ("phone", {"icc": "own", "long": 0, "sharpen": "none"}, "png", True), ("phone", {}, "tiff", False),
    ("masters", {}, "tiff", False), ("srgb", {"format": "jxl"}, "tiff", False)])
def test_what_goes_in_one_step(task, opts, kind, yes):
    o = convert.clean_options(task, opts)
    assert convert.straight(task, o, item(kind)) is yes
    assert o.get("icc") != "own" or o["format"] == "jxl"              # never a JPEG in a wide space


def test_the_command():
    c = engine.recompress_cmd("E:/x/a.jxl", "E:/y", 1, 7)
    assert "--output-icc" not in c and c[c.index("--on-scan") + 1] == "skip" and "--on-downgrade" not in c
    c = engine.recompress_cmd("E:/x/a.jxl", "E:/y", 1, 7, icc="sRGB", long_side=2048, shrinks=True)
    assert c[c.index("--on-downgrade") + 1] == c[c.index("--on-regeneration") + 1] == "convert"
    assert [convert.shrinks({"long": n}, item("jxl")) for n in (0, 2048, 4000, 5000, None)] == [False, True, False, False, False]
    assert engine.recompress_cmd("E:/x/a.jxl", "E:/y", 1, 7, as_asked=True).count("--on-scan") == 1


@pytest.fixture(scope="module")
def page(jxls, tmp_path_factory):
    with drive.Session([jxls / "in"], data=tmp_path_factory.mktemp("data"), size=(1200, 860)) as s:
        s.wait("App.photos?.done")
        s.js("language('en'); App.state.settings.hinted = true")
        yield s
        assert not [x for x in s.log if "409" not in x], s.log


@needs
@browser
def test_the_card_and_its_page(page):
    page.js("go('convert')")
    page.wait("Convert.plan && !Convert.waiting")
    assert page.js("$$('.tasks button').map(b => b.dataset.task)") == ["tiff", "jpeg", "srgb", "phone", "light"]
    page.js("$('[data-task=light]').click()")
    page.wait("Convert.plan?.task === 'light' && !Convert.waiting")
    said = lambda: page.js("$('#cv-panel').innerText")
    assert "in - Lighter JXL" in said() and "4 JXLs become lighter JXLs, in the same size. Distance 1." in said()
    assert "2 of these have a loss already" in said() and "Colours: they stay as they are" in said()
    assert page.js("$('.recipe-is').textContent") == "This is the recipe for a lighter JXL." and page.js("!$('#convert .pick .link')")      # Compare shows sRGB: no way there
    assert page.js("$$('#convert .pick option').map(o => o.value)") == ["0.2", "0.5", "0.7", "1", "2", "5", "10", "15", "other"]
    page.js("[...$$('#cv .seg button')].find(b => b.textContent === '2048').click()")
    page.wait("Convert.plan?.opts.long === 2048 && !Convert.waiting")
    assert "JXLs of up to 2,048 pixels" in said() and page.js("!!$('.recipe-use')")
    page.js("[...$$('#cv .seg button')].find(b => b.textContent === 'sRGB').click()")
    page.wait("Convert.plan?.opts.icc === 'srgb' && !Convert.waiting")
    assert "sRGB JXLs of up to 2,048 pixels" in said() and "Colours: " in said() and "sRGB" in said() and page.js("!!$('#convert .pick .link')")
    page.js("$('.recipe-use').click()")
    page.wait("Convert.plan?.opts.icc === 'own' && Convert.plan.opts.long === 0 && !Convert.waiting")
    page.js("$('[data-task=phone]').click()")
    page.wait("Convert.plan?.task === 'phone' && !Convert.waiting")
    assert page.js("Convert.opts.phone.long") == 3072 and "Smaller copies" in said()                     # a recipe each
    page.js("App.kinds = new Set(['tiff']); Convert.touched = false")
    assert page.js("Convert.tasks") == ["masters", "srgb", "phone"]                                         # nobody with TIFFs is asked


@needs
@browser
def test_what_is_said_at_the_end(page):
    page.js("App.kinds = new Set(['jxl'])")
    why = "source is lossless (d=0): this is the FIRST lossy generation | film scan (raw): a lossy re-encode loses what only a new scan could bring back (--on-scan)"
    assert "what only a new scan brings back" in page.js(f"whyKept({json.dumps(why)})")
    assert page.js("t('res.copied', {n: 2})") == "2 would not have become smaller: copied as they are."
