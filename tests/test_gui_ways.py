"""The modes 0 to 8 in Convert (gui/ways.py, gui/where.py, gui/convert.py).

The heart of it: the window beside one plain run of the scripts with --mode N, over
the same folder: the same files under the same names in the same places, the same
pixels and tags. For each kind of work and each number it is offered in:

                                     0   8   1   3   4   5   2   6   7
  masters (TIFF, PNG, JPEG)          x   x   x   x   x   x   x   x   x
  JPEGs kept whole                   x   x   x   x   x   x   x   x   x
  TIFFs back                         -   -   x   x   -   x   x   x   x
  JPEGs back                         x   x   x   x   x   x   x   x   x
  copies as JPEG                     x   x   x   x   x   x   x   x   x
  copies as JXL                      -   -   x   x   x   x   x   x   x
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
imagecodecs = pytest.importorskip("imagecodecs")

from _kept_bytecode import copy_scripts  # noqa: E402
from gui import calls, convert, engine, library, memory, paths, server, shell, ways  # noqa: E402

pytestmark = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs the tools")
NAME, FLAT = "Viagem 写真", "tudo"
WIDE = imagecodecs.cms_profile("rgb", whitepoint=[0.3457, 0.3585], gamma=2.2, primaries=[0.7347, 0.2653, 0.1596, 0.8404, 0.0366, 0.0001])


def picture(seed, kind=np.uint16, shape=(90, 120, 3)):
    y, x = np.mgrid[0:shape[0], 0:shape[1]]
    a = np.stack([x * 500, y * 600, (x * 3 + y * 5) * 60 + seed * 900], -1).astype(np.uint16)
    a = a if len(shape) == 3 else np.ascontiguousarray(a[..., 0])
    return a if kind is np.uint16 else np.ascontiguousarray((a >> 8).astype(np.uint8))


def run(script, *words, code=0):
    p = subprocess.run(paths.script_command(script) + [str(w) for w in words], capture_output=True, text=True, encoding="utf-8", errors="replace", env=paths.child_env(), stdin=subprocess.DEVNULL)
    assert p.returncode == code, p.stdout[-1500:] + p.stderr[-800:]
    return p.stdout


@pytest.fixture(autouse=True)
def always_four(monkeypatch):
    """How many side by side goes by the memory that is free; the page sends it along, these calls do not."""
    monkeypatch.setattr(convert, "lanes_default", lambda: 4)


@pytest.fixture(scope="session")
def photos(tmp_path_factory):
    """A library with something of each kind; the JXLs were made by the scripts."""
    from PIL import Image
    t = tmp_path_factory.mktemp("ways") / NAME
    for d in ("TIFF/deep", "_EXPORT/TIFF16", "_EXPORT/Print/sub", "_EXPORT/JXL16", "pics", "JXL"):
        (t / d).mkdir(parents=True)
    tif = lambda rel, a, **k: tifffile.imwrite(t / rel, a, **{"photometric": "rgb" if a.ndim == 3 else "minisblack", "software": "Capture One", "iccprofile": WIDE if a.ndim == 3 else None, **k})
    tif("top.tif", picture(1)), tif("TIFF/a.tif", picture(2)), tif("TIFF/deep/grey.tif", picture(3, shape=(90, 120)))
    tif("_EXPORT/TIFF16/d.tif", picture(4)), tif("_EXPORT/Print/sub/eight.tif", picture(5, np.uint8)), tif("_EXPORT/Print/none.tif", picture(6), iccprofile=None)
    with tifffile.TiffWriter(t / "TIFF/deep/scan.tif") as w:
        w.write(picture(7), photometric="rgb", software="SilverFast 8")
        w.write(picture(8, shape=(90, 120)), photometric="minisblack")
    jpg = lambda rel, n, **k: Image.fromarray(picture(n, np.uint8)).save(t / rel, quality=92, **k)
    jpg("TIFF/a.jpg", 9), jpg("pics/写真.jpg", 10, icc_profile=WIDE), jpg("_EXPORT/Print/web.JPG", 11), jpg("top2.jpg", 12)
    Image.fromarray(picture(13, np.uint8)).save(t / "pics/q.png"), Image.fromarray(picture(14, np.uint8)).save(t / "_EXPORT/p.png")
    for d in (0, 0.1, 1):
        s = t.parent / f"d{d}"
        s.mkdir()
        tifffile.imwrite(s / f"m{d}.tif".replace("0.1", "01"), picture(20 + int(d * 10)), photometric="rgb", software="Capture One", iccprofile=WIDE)
        run(engine.ENCODER, s, t / ("_EXPORT/JXL16" if d == 1 else "JXL"), "--mode", 0, "--distance", d, "--effort", 3)
    s = t.parent / "p"
    s.mkdir()
    for n in ("packed", "packed2"):
        Image.fromarray(picture(30, np.uint8)).save(s / f"{n}.jpg", quality=95)
    run(engine.TRANSCODER, s / "packed.jpg", t, "--force-transcode", "--mode", 0)
    run(engine.TRANSCODER, s / "packed2.jpg", t / "_EXPORT/JXL16", "--force-transcode", "--mode", 0)
    run(engine.RECOMPRESSOR, t / "JXL/m0.jxl", t / "_EXPORT/JXL16", "--mode", 0, "--distance", 1, "--effort", 3, "--output-icc", "sRGB", "--rename-from", "m0", "--rename-to", "copy")
    old = time.time() - 9000
    for f in t.rglob("*"):
        if f.is_file():
            os.utime(f, (old, old))
    return t


def files(folder):
    return {f.relative_to(folder).as_posix(): (f.read_bytes(), f.stat().st_mtime_ns) for f in Path(folder).rglob("*") if f.is_file()}


@contextlib.contextmanager
def without(folder, *ends):
    """These are not there for a moment: a script takes PNGs and JPEGs with the same words."""
    away = folder.parent / "away"
    gone = [f for f in folder.rglob("*") if f.is_file() and f.name.lower().endswith(ends)]
    for n, f in enumerate(gone):
        away.mkdir(exist_ok=True)
        os.replace(f, away / str(n))
    yield
    for n, f in enumerate(gone):
        os.replace(away / str(n), f)


JPEG, D = (".jpg", ".jpeg"), {"masters": 0.1, "copies": 2}
OPTS = {"masters": {"d": 0.1, "e": 1, "verify": False}, "pack": {"e": 1, "verify": False}, "tiff": {}, "jpeg": {},
        "srgb": {"format": "jpeg", "quality": 90}, "phone": {"format": "jxl", "d": 2, "e": 1, "long": 0, "sharpen": "none"}}
KINDS = {"masters": ["tiff", "png", "jpeg"], "pack": ["jpeg"], "tiff": ["jxl"], "jpeg": ["jxl"], "srgb": ["jxl"], "phone": ["jxl"]}


def scripts(work, n, t):
    """The same by the scripts alone."""
    sub = {"masters": "TIFF16", "pack": "Print", "tiff": "JXL16", "jpeg": "JXL16", "srgb": "JXL16", "phone": "JXL16"}[work]
    at = [t, *([t.parent / FLAT] if n == 2 else []), "--mode", n, *(["--export-subfolder", sub] if n == 7 else [])]
    if work in ("masters", "pack"):
        if work == "masters":
            run(engine.ENCODER, *at, "--distance", 0.1, "--effort", 1)
            with without(t, *JPEG, ".jxl"):
                run(engine.TRANSCODER, *at, "--force-convert", "--distance", 0, "--effort", 1)
        with without(t, "a.jpg") if work == "masters" and n in (0, 2, 4, 8) and n != 4 else contextlib.nullcontext():      # (its TIFF takes that name)
            run(engine.TRANSCODER, *at, "--force-transcode", "--effort", 1)
    elif work == "tiff":
        run(engine.DECODER, *at)
    elif work == "jpeg":
        with without(t, "m0.jxl", "m01.jxl", "m1.jxl", "copy.jxl"):   # (they hold no JPEG: errors to the script, named by the window)
            run(engine.TRANSCODER, *at, "--force-transcode", "--decode")
    elif work == "srgb":
        run(engine.TRANSCODER, *at, "--force-convert", "--decode", "--format", "jpeg", "--to-srgb", "--quality", 90)
    else:
        run(engine.RECOMPRESSOR, *at, "--distance", 2, "--effort", 1, "--output-icc", "sRGB", "--jbrd-policy", "convert", "--no-preflight")
    return sub if n == 7 else ""


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JXLPHOTO_SETTINGS", "")
    a = server.App(shell.NoShell())
    yield a
    a.close()


def until(f, seconds=90):
    end = time.time() + seconds
    while not f():
        assert time.time() < end
        time.sleep(0.01)


def opened(app, *picked):
    app.open_paths([str(p) for p in picked])
    until(lambda: app.col.done)
    app.about_known.wait(60)


def ask(app, work, way, **more):
    q = {"task": work, "kinds": KINDS[work], "opts": OPTS[work], "way": way, **more}
    p = app.call("plan", q)
    if p["reading"]:
        until(lambda: app.col.tiffs is not None)
        p = app.call("plan", q)
    return q, p


def go(app, work, way, **more):
    q, p = ask(app, work, way, **more)
    if not p["todo"]:
        return p, None
    app.call("run", {**q, "seen": p["sign"]})
    app.run.wait(120)
    return p, app.run.public()


def pixels(f):
    if f.suffix == ".jxl":
        r = subprocess.run([paths.tool("djxl"), str(f), "-", "--output_format=pam", "--quiet"], capture_output=True)
        assert not r.returncode, f
        return r.stdout
    if f.suffix == ".tif":
        with tifffile.TiffFile(f) as t:
            return [p.asarray().tobytes() for p in t.pages]
    return imagecodecs.jpeg8_decode(f.read_bytes()).tobytes()


SKIP = ("System:", "File:FileModifyDate", "ExifTool:", "SourceFile")
WHEN = ("HistoryWhen", "MetadataDate", "ModifyDate", "CreateDate")


def tags(folder):
    r = subprocess.run([paths.tool("exiftool"), "-r", "-j", "-G1", "-a", "-struct", "-charset", "filename=UTF8", "-api", "largefilesupport=1", "-ext", "jxl", "-ext", "tif", "-ext", "jpg", "."],
                       capture_output=True, cwd=folder)
    def clean(k, v):
        return "When" if any(w in k for w in WHEN) else [{a: b for a, b in x.items() if a != "When"} if isinstance(x, dict) else x for x in v] if isinstance(v, list) else v
    return {x["SourceFile"].removeprefix("./"): {k: clean(k, v) for k, v in x.items() if not k.startswith(SKIP)} for x in json.loads(r.stdout or b"[]")}


PAIRS = [(w, n) for w in OPTS for n in range(9) if n not in ways.cannot(w, OPTS[w], KINDS[w])]


@pytest.mark.parametrize("work,n", PAIRS)
def test_beside_one_plain_run_of_the_scripts(app, photos, tmp_path, work, n):
    t, ref, mine = tmp_path / "l" / NAME, tmp_path / "ref", tmp_path / "mine"
    shutil.copytree(photos, t)
    base, before = t.parent, files(t)
    sub = scripts(work, n, t)

    def take(where):
        """What is new goes there; what was there is as it was."""
        now = files(base)
        for k in [k for k in before if k.endswith("checksums.md5") and now[f"{NAME}/{k}"] != before[k]]:      # (it grows by the new lines)
            (where / NAME / k).parent.mkdir(parents=True, exist_ok=True)
            (where / NAME / k).write_bytes(now[f"{NAME}/{k}"][0])
            (t / k).write_bytes(before[k][0])
            os.utime(t / k, ns=(before[k][1],) * 2)
            now[f"{NAME}/{k}"] = before[k]
        assert {k: now.get(f"{NAME}/{k}") for k in before} == before
        for k in now:
            if k.removeprefix(NAME + "/") not in before or not k.startswith(NAME):
                (where / k).parent.mkdir(parents=True, exist_ok=True)
                os.replace(base / k, where / k)
        for d in sorted((x for x in base.rglob("*") if x.is_dir()), key=lambda x: -len(str(x))):
            if not any(d.iterdir()):
                d.rmdir()
    take(ref)
    opened(app, t)
    app.shell.pick_folder = lambda title: str(base / FLAT)
    if n == 2:
        (base / FLAT).mkdir()
        got = app.call("out", {"task": work, "way": 2})["out"]
        if work in convert.BACK:                                      # what comes back gets a folder of its own there
            assert got == str(base / FLAT / convert.default_out(app.col, work).rsplit(os.sep, 1)[1])
    p, r = go(app, work, {"n": n, "sub": sub})
    assert r["failed_n"] == 0, r["failed"]
    if n == 2 and work in convert.BACK:
        for f in list(Path(got).iterdir()):
            os.replace(f, base / FLAT / f.name)
        Path(got).rmdir()
    take(mine)
    a, b = files(ref), files(mine)
    left = {f.name for f in ref.rglob("jxlphoto_not_perfect.txt")}
    a, b = ({k: v for k, v in x.items() if not k.endswith("jxlphoto_not_perfect.txt")} for x in (a, b))
    assert set(a) == set(b) and len(a) > 0, left
    for k in a:
        if k.endswith("checksums.md5"):
            assert sorted(a[k][0].splitlines()) == sorted(b[k][0].splitlines()), k
        else:
            assert pixels(ref / k) == pixels(mine / k), k
    x, y = tags(ref), tags(mine)
    assert set(x) == set(y) and x
    for k in x:
        assert {i: (x[k].get(i), y[k].get(i)) for i in x[k].keys() | y[k].keys() if x[k].get(i) != y[k].get(i)} == {}, k
    # What it said is what it did: the places, how many, and who stays out.
    assert p["todo"] == r["ok"] + r["kept_n"] and sum(x["new"] for x in p["tree"]) == p["todo"]
    assert p["todo"] + p["exists_n"] + p["clash_n"] + p["notfor_n"] + p["left_n"] <= p["of"]


def test_nothing_is_offered_that_would_take_the_place_of_a_master(app, photos, tmp_path):
    opened(app, photos)
    for work, bad in (("tiff", {0, 4, 8}), ("phone", {0, 8}), ("srgb", set()), ("jpeg", set()), ("masters", set())):
        said = app.call("ways", {"task": work, "opts": OPTS[work], "kinds": KINDS[work]})
        assert set(said["no"]) == bad, work
        for n in bad:
            with pytest.raises(calls.Problem, match="way.no"):
                ask(app, work, {"n": n})


@pytest.mark.parametrize("fmt,n", [(f, n) for f in ("jpeg", "jxl") for n in range(9) if not (f == "jxl" and n in (0, 8))])
def test_copies_of_tiffs_pngs_and_jpegs(app, photos, tmp_path, fmt, n):
    """Which photos: those the script of their kind takes. Where to: where a copy of their
    lossless JXL would go, by the script that writes it. One loss, in every mode."""
    t, twin = tmp_path / "l" / NAME, tmp_path / "x" / NAME
    shutil.copytree(photos, t, ignore=shutil.ignore_patterns("*.jxl", "*.md5"))
    before = files(t)
    # The same tree of lossless JXLs, made by the scripts; then their second run over it.
    shutil.copytree(t, twin)
    (twin / "TIFF/a.jpg").unlink()                                    # its TIFF is the better one of that name
    run(engine.ENCODER, twin, "--mode", 8, "--distance", 0, "--effort", 1)
    run(engine.TRANSCODER, twin, "--force-transcode", "--mode", 8, "--effort", 1)
    with without(twin, *JPEG, ".jxl"):
        run(engine.TRANSCODER, twin, "--force-convert", "--mode", 8, "--distance", 0, "--effort", 1)
    for f in [f for f in twin.rglob("*") if f.is_file() and f.suffix != ".jxl" or f.name == "scan_page1.jxl"]:
        f.unlink()
    had = files(twin.parent)
    at = [twin, *([twin.parent / FLAT] if n == 2 else []), "--mode", n, *(["--export-subfolder", "Print"] if n == 7 else [])]
    if fmt == "jpeg":
        run(engine.TRANSCODER, *at, "--force-convert", "--decode", "--format", "jpeg", "--to-srgb", "--quality", 90)
    else:
        run(engine.RECOMPRESSOR, *at, "--distance", 2, "--effort", 1, "--output-icc", "sRGB", "--jbrd-policy", "convert", "--no-preflight")
    want = {k for k in files(twin.parent) if k not in had and not k.endswith(".txt")}
    opened(app, t)
    app.shell.pick_folder = lambda title: str(t.parent / FLAT)
    if n == 2:
        app.call("out", {"task": "srgb", "way": 2})
    beside = {f"{NAME}/{k}.jpg" for k in ("pics/写真", "_EXPORT/Print/web", "top2", "TIFF/a")} if fmt == "jpeg" and n in (0, 8) else set()      # these would have the names of the photos
    p, r = go(app, "srgb", {"n": n, "sub": "Print" if n == 7 else ""}, kinds=["tiff", "png", "jpeg"], opts=OPTS["srgb" if fmt == "jpeg" else "phone"])
    assert r["failed_n"] == r["kept_n"] == 0, r
    got = {k for k in files(t.parent) if k.removeprefix(NAME + "/") not in before and not k.endswith(".txt")}
    assert got == want - beside and got
    for k in got:
        assert pixels(t.parent / k) == pixels(twin.parent / k), k
    assert {k: files(t)[k] for k in before} == before
    said = {(x["why"], x["n"]) for x in p["left"]}
    assert bool(beside) <= (("own_name", {0: 1, 8: 4}.get(n)) in said)


# --- whose names -----------------------------------------------------------------------------------------

SETTINGS = {"jxl_tiff_encoder": {"JXL_FOLDER_NAME": "MEUS", "EXPORT_MARKER": "_SAIDA", "EXPORT_JXL_FOLDER": "PRONTAS"}}


def tree_of(folder, *names):
    for n in names:
        (folder / n).parent.mkdir(parents=True, exist_ok=True)
        tifffile.imwrite(folder / n, picture(1), photometric="rgb", software="Capture One")
    return folder


def places(app, way, **more):
    _, p = ask(app, "masters", way, kinds=["tiff"], **more)
    q = convert.plan_of(app, {"task": "masters", "kinds": ["tiff"], "opts": OPTS["masters"], "way": way})
    top = os.path.dirname(app.col.root)
    return p, {os.path.relpath(i.path, top).replace(os.sep, "/"): os.path.relpath(f, top).replace(os.sep, "/") for i, f, _ in q.todo}


def dry(folder, n, **env):
    """What the encoder says it would do, over the disk."""
    p = subprocess.run(paths.script_command(engine.ENCODER) + [str(folder), "--mode", str(n), "--dry-run"], capture_output=True, text=True, encoding="utf-8", env={**paths.child_env(), **env}, stdin=subprocess.DEVNULL)
    out = {}
    for name, to in re.findall(r"DRY \| (.+?) page0 > (.+?)\r?$", p.stdout, re.M):
        source = next(f for f in folder.rglob(name))
        out[source.relative_to(folder.parent).as_posix()] = Path(to).parent.relative_to(folder.parent).as_posix()
    return out


def test_the_settings_file_of_the_user_holds(app, tmp_path, monkeypatch):
    t = tree_of(tmp_path / "T", "a/x.tif", "a/deep/y.tif", "_SAIDA/Q/z.tif", "_EXPORT/w.tif")
    f = tmp_path / "settings.json"
    monkeypatch.setenv("JXLPHOTO_SETTINGS", str(f))
    opened(app, t)
    assert places(app, {"n": 3, "sub": ""})[1] == {f"T/{k}": f"T/{v}/JXL_16bits" for k, v in (("a/x.tif", "a"), ("a/deep/y.tif", "a/deep"), ("_SAIDA/Q/z.tif", "_SAIDA/Q"), ("_EXPORT/w.tif", "_EXPORT"))}
    f.write_text(json.dumps(SETTINGS), "utf-8")                        # (written while the photos are open)
    p, at = places(app, {"n": 3, "sub": ""})
    assert at == {"T/a/x.tif": "T/a/MEUS", "T/_SAIDA/Q/z.tif": "T/_SAIDA/Q/MEUS", "T/_EXPORT/w.tif": "T/_EXPORT/MEUS", "T/a/deep/y.tif": "T/a/deep/MEUS"} == dry(t, 3) and not p["left"]
    p, at = places(app, {"n": 6, "sub": ""})
    assert at == {"T/_SAIDA/Q/z.tif": "T/_SAIDA/PRONTAS"} == dry(t, 6) and [(x["why"], x["n"]) for x in p["left"]] == [("outside", 3)]
    names = app.call("ways", {"task": "masters", "kinds": ["tiff"], "opts": {}})["names"]
    assert (names["5"], names["6"], names["marker"]) == ("MEUS", "PRONTAS", "_SAIDA")


# --- the folders as the page shows them ---------------------------------------------------------------------

class P:
    """As much of a plan as the tree needs."""

    def __init__(self, todo, way=None, out="E:\\F\\Trip - JXL masters", opened=True):
        self.way, self.out, self.opened = way, out, opened
        self.todo = [(type("I", (), {"path": f"E:\\F\\{a}"})(), f"E:\\F\\{b}", "x.jxl") for a, b in todo]


def shown(plan, tops=("E:\\F\\Trip",)):
    return [x["in"] + x["name"] + "".join(f" {k}{x[k]}" for k in ("n", "new") if x[k]) + ("*" if x["fresh"] else "") for x in ways.tree(plan, list(tops))]


def test_the_tree():
    beach = "Trip\\Beach\\_EXPORT\\"
    assert shown(P([(f"{beach}TIFF16\\{i}.tif", f"{beach}16B_JXL") for i in range(6)], {"n": 7})) == \
        ["Trip\\", "└ Beach\\_EXPORT\\", "  ├ TIFF16\\ n6", "  └ 16B_JXL\\ new6*"]
    assert shown(P([("Trip\\a\\1.tif", "Trip - JXL masters\\a"), ("Trip\\b\\c\\1.tif", "Trip - JXL masters\\b\\c"), ("Trip\\b\\d\\1.tif", "Trip - JXL masters\\b\\d")])) == \
        ["Trip\\ n3", "Trip - JXL masters\\*", "├ a\\ new1*", "└ b\\*", "  ├ c\\ new1*", "  └ d\\ new1*"]
    assert shown(P([("Trip\\1.tif", "Trip"), ("Trip\\a\\2.tif", "Trip\\a")], {"n": 8})) == ["Trip\\ n1 new1", "└ a\\ n1 new1"]
    assert shown(P([("Trip\\1.tif", "JXL_16bits")], {"n": 5})) == ["Trip\\ n1", "E:\\F\\JXL_16bits\\ new1*"]             # beside what was opened: the whole place
    assert shown(P([("Trip\\1.tif", "Trip"), ("Other\\2.tif", "Other")], {"n": 8}), ["E:\\F\\Trip", "E:\\F\\Other"]) == ["Other\\ n1 new1", "Trip\\ n1 new1"]
    # Never a bare name but of a folder that was opened, and of the new folder beside it.
    inside = "E:\\F\\_EXPORT\\R\\S"
    assert shown(P([("_EXPORT\\R\\S\\1.tif", "_EXPORT\\16B_JXL\\S")], {"n": 6}), [inside]) == ["S\\ n1", "E:\\F\\_EXPORT\\16B_JXL\\S\\ new1*"]
    two = [("a\\S\\1.tif", "a\\JXL_16bits"), ("b\\T\\2.tif", "b\\JXL_16bits")]
    tops = ["E:\\F\\a\\S", "E:\\F\\b\\T"]
    assert shown(P(two, {"n": 5}, opened=False), tops) == ["E:\\F\\a\\S\\ n1", "E:\\F\\b\\T\\ n1", "E:\\F\\a\\JXL_16bits\\ new1*", "E:\\F\\b\\JXL_16bits\\ new1*"]
    assert shown(P([(a.replace("T", "S"), b) for a, b in two], {"n": 5}), [t.replace("T", "S") for t in tops])[:2] == ["E:\\F\\a\\S\\ n1", "E:\\F\\b\\S\\ n1"]
    assert shown(P([("Trip\\1.tif", "Out\\All")], out="E:\\F\\Out\\All")) == ["Trip\\ n1", "E:\\F\\Out\\All\\ new1*"]      # a folder somebody chose
    assert [x["whole"] for x in ways.tree(P(two, {"n": 5}, opened=False), tops)] == [True] * 4 and not any(x["whole"] for x in ways.tree(P([("Trip\\a\\b\\1.tif", "Trip\\a\\b\\J")], {"n": 3}), ["E:\\F\\Trip"]))
    assert shown(P([], {"n": 8})) == []
    many = P([(f"Trip\\{i}\\_EXPORT\\T\\1.tif", f"Trip\\{i}\\_EXPORT\\J") for i in range(4000)], {"n": 6})
    t = time.perf_counter()
    assert len(shown(many)) == 1 + 3 * 4000 and time.perf_counter() - t < 2


# --- what stands in the way -------------------------------------------------------------------------------------

def test_photos_a_way_does_not_take(app, tmp_path):
    t = tree_of(tmp_path / "T", "top.tif", "a/x.tif", "_EXPORT/T/y.tif", "_EXPORT/16B_TIFF/back.tif", "_EXPORT/z.tif")
    opened(app, t)
    left = lambda n, sub="": {(x["why"], tuple(i["name"] for i in x["items"])) for x in ask(app, "masters", {"n": n, "sub": sub}, kinds=["tiff"])[1]["left"]}
    assert left(0) == left(1) == {("sub", ("back.tif", "y.tif", "z.tif", "x.tif"))}
    assert left(6) == {("outside", ("x.tif", "top.tif")), ("own", ("back.tif",))}
    assert left(7, "T") == {("outside", ("back.tif", "z.tif", "x.tif", "top.tif"))} and left(3) == left(4) == left(5) == left(8) == set()
    _, p = ask(app, "masters", {"n": 7, "sub": "nowhere"}, kinds=["tiff"])
    assert p["todo"] == 0 and p["left_n"] == 5 and p["tree"] == []
    for bad in ({"n": 7}, {"n": 7, "sub": "..\\x"}, {"n": 7, "sub": 3}):
        with pytest.raises(calls.Problem):
            ask(app, "masters", bad, kinds=["tiff"])
    assert ask(app, "masters", {"n": 9}, kinds=["tiff"])[1]["way"] is None
    with pytest.raises(calls.Problem, match="way.no_folder"):
        ask(app, "masters", {"n": 2}, kinds=["tiff"])


def test_photos_that_were_picked_and_several_folders(app, tmp_path):
    t = tree_of(tmp_path / "T", "a/x.tif", "a/y.tif", "_EXPORT/T/z.tif", "_EXPORT/U/w.tif", "b/deep/v.tif")
    opened(app, t / "a/x.tif", t / "_EXPORT/T/z.tif")
    at = lambda n, sub="": {i.name: os.path.relpath(f, t).replace(os.sep, "/") for i, f, _ in convert.plan_of(app, {"task": "masters", "kinds": ["tiff"], "opts": {}, "way": {"n": n, "sub": sub}}).todo}
    assert at(0) == {"x.tif": "a", "z.tif": "_EXPORT/T"} == at(8)                                 # each in its own folder
    assert at(6) == {"z.tif": "_EXPORT/16B_JXL"} == at(7, "T") and at(5) == {"x.tif": "JXL_16bits", "z.tif": "_EXPORT/JXL_16bits"}
    opened(app, t / "a", t / "b")
    assert at(0) == {"x.tif": "a", "y.tif": "a"} and at(3) == {"x.tif": "a/JXL_16bits", "y.tif": "a/JXL_16bits", "v.tif": "b/deep/JXL_16bits"}
    opened(app, t / "_EXPORT/T")                                      # a folder inside the export folder: the marker lies above it
    assert at(6) == {"z.tif": "_EXPORT/16B_JXL"}


def test_two_photos_on_one_name_by_the_way(app, tmp_path):
    """From different folders: neither. One folder further they have places of their own."""
    t = tree_of(tmp_path / "T", "a/x.tif", "b/x.tif", "_EXPORT/P/x.tif", "_EXPORT/Q/x.tif", "a/y.tif")
    opened(app, t)
    app.shell.pick_folder = lambda title: str(tmp_path / FLAT)
    app.call("out", {"task": "masters", "way": 2})
    for n, clash in ((2, 4), (3, 0), (8, 0), (6, 2), (5, 4)):
        _, p = ask(app, "masters", {"n": n, "sub": ""}, kinds=["tiff"])
        assert p["clash_n"] == clash, n
        assert clash == 0 or {os.path.basename(x["with"]) for x in p["clash"]} == {"x.tif"} and all(os.sep in x["with"] for x in p["clash"])


def test_the_press_is_for_the_place_too(app, tmp_path, monkeypatch):
    t = tree_of(tmp_path / "T", "a/x.tif", "_EXPORT/P/y.tif")
    f = tmp_path / "settings.json"
    monkeypatch.setenv("JXLPHOTO_SETTINGS", str(f))
    opened(app, t)
    q, p = ask(app, "masters", {"n": 3, "sub": ""}, kinds=["tiff"])
    for other, why in (({"way": {"n": 5, "sub": ""}}, {"way", "photos"}), ({"way": None}, {"way", "photos", "out"})):
        with pytest.raises(calls.Problem, match="run.changed") as e:
            app.call("run", {**q, **other, "seen": p["sign"]})
        assert set(e.value.detail.split(",")) == why
    f.write_text(json.dumps(SETTINGS), "utf-8")                        # another name for the folders since
    with pytest.raises(calls.Problem, match="run.changed"):
        app.call("run", {**q, "seen": p["sign"]})
    assert not app.run and {x.name for x in t.rglob("*") if x.is_dir()} == {"a", "_EXPORT", "P"}      # nothing began, no folder was made


def test_again_with_what_is_there(app, tmp_path):
    t = tree_of(tmp_path / "T", "a/x.tif", "a/y.tif")
    opened(app, t)
    p, r = go(app, "masters", {"n": 3, "sub": ""}, kinds=["tiff"])
    assert r["ok"] == 2 and r["way"] == {"n": 3, "sub": ""} and r["folders_n"] == 1
    made = files(t)
    (t / "a/JXL_16bits/note.txt").write_text("mine")
    (t / "a/JXL_16bits/y.jxl").unlink()
    opened(app, t)                                                    # its JXLs are among the photos now
    assert app.col.public()["kinds"]["jxl"]["n"] == 1
    p, r = go(app, "masters", {"n": 3, "sub": ""}, kinds=["tiff"])
    assert (p["todo"], p["exists_n"], r["ok"]) == (1, 1, 1) and (t / "a/JXL_16bits/note.txt").read_text() == "mine"
    assert files(t)["a/JXL_16bits/x.jxl"] == made["a/JXL_16bits/x.jxl"]


def test_a_folder_nobody_may_write_in_fails_at_once_and_what_was_made_goes(app, tmp_path):
    t = tree_of(tmp_path / "T", "a/x.tif", "a/y.tif", "b/z.tif")
    opened(app, t)
    subprocess.run(["icacls", str(t / "a"), "/deny", "*S-1-1-0:(OI)(CI)(WD,AD)"], check=True, capture_output=True)
    try:
        p, r = go(app, "masters", {"n": 8, "sub": ""}, kinds=["tiff"])
        assert (r["ok"], r["failed_n"]) == (1, 2) and {f["key"] for f in r["failed"]} == {"fail.no_write"}
        assert {f["name"] for f in r["failed"]} == {"x.tif", "y.tif"} and [i["class"] for i in memory.of_convert(app.run)["items"]] == ["environment"] * 2
    finally:
        subprocess.run(["icacls", str(t / "a"), "/remove:d", "*S-1-1-0"], check=True, capture_output=True)
    (t / "b/cut.tif").write_bytes((t / "b/z.tif").read_bytes()[:200])
    os.replace(t / "b/cut.tif", t / "b/z.tif")
    shutil.rmtree(t / "a")
    opened(app, t)
    i = app.col.items[0]
    i.ok, i.pages = True, ["z.jxl"]                                    # (it broke after the look)
    _, r = go(app, "masters", {"n": 3, "sub": ""}, kinds=["tiff"])
    assert r["failed_n"] == 1 and not (t / "b/JXL_16bits").exists()      # made for it, and nothing came into it


def test_a_name_too_long_by_itself(app, tmp_path):
    """As long as the scripts can make them, measured: 201 letters of a TIFF, 214 of a JPEG."""
    items = [library.Item(f"{k}{n}", str(tmp_path / ("a" * n + e)), "", 1) for k, e, n in (("t", ".png", 201), ("t", ".png", 202), ("j", ".jpg", 214), ("j", ".jpg", 215), ("j", ".jpg", 250))]
    p = convert.Plan(items, "masters", {}, str(tmp_path / "out"))
    assert [i.id for i, *_ in p.todo] == ["t201", "j214"] and [(i.id, w) for i, w in p.notfor] == [(k, "why.name_too_long") for k in ("t202", "j215", "j250")]
    assert "why.name_too_long" in memory.UNFIT


@pytest.mark.parametrize("folder,name,bad", [(240, 10, True), (200, 10, False), (215, 10, True), (150, 90, True)])
def test_names_too_long_for_this_windows(monkeypatch, folder, name, bad):
    monkeypatch.setattr(convert, "long_names", lambda: False)
    assert convert.too_long("x" * folder, "y" * name) is bad
    monkeypatch.setattr(convert, "long_names", lambda: True)
    assert not convert.too_long("x" * folder, "y" * name)


# --- who answers ------------------------------------------------------------------------------------------------------

def test_a_chosen_jxl_photo_answers_with_its_own_names(app, tmp_path, monkeypatch):
    from gui import toolkit
    kit = tmp_path / "kit"
    kit.mkdir()
    copy_scripts(kit)
    t = tree_of(tmp_path / "T", "a/x.tif")
    monkeypatch.setattr(toolkit, "chosen", lambda: str(kit))
    opened(app, t)
    assert places(app, {"n": 3, "sub": ""})[1] == {"T/a/x.tif": "T/a/JXL_16bits"}
    f = kit / "jxl_tiff_encoder.py"
    text = f.read_text("utf-8")
    assert text.count('JXL_FOLDER_NAME = "JXL_16bits"') == 1
    f.write_text(text.replace('JXL_FOLDER_NAME = "JXL_16bits"', 'JXL_FOLDER_NAME = "MASTERS"'), "utf-8")
    assert places(app, {"n": 3, "sub": ""})[1] == {"T/a/x.tif": "T/a/MASTERS"}
    f.write_text(text.replace("def _planned_pairs(", "def _planned_pears("), "utf-8")      # one that is too old to know
    with pytest.raises(calls.Problem, match="way.no_answer"):
        ask(app, "masters", {"n": 3, "sub": ""}, kinds=["tiff"])
    r = app.call("ways", {"task": "masters", "kinds": ["tiff"], "opts": {}, "hint": True})
    assert r["bad"] == "way.no_answer" and not r["names"] and r["hint"] is None
    assert ask(app, "masters", None, kinds=["tiff"])[1]["todo"] == 1                               # the new folder needs nobody


def test_the_one_proposal(app, tmp_path, monkeypatch):
    t = tree_of(tmp_path / "T", "a/x.tif", "a/y.tif", "_EXPORT/P/z.tif")
    said = lambda **k: app.call("ways", {"task": "masters", "kinds": ["tiff"], "opts": OPTS["masters"], "hint": True, **k})["hint"]
    opened(app, t)
    assert said() == {"k": "auto", "n": 7, "sub": "P", "in": 1, "of": 3} and said(hint=False) is None
    monkeypatch.setattr(app.today, "owners", lambda folders: ["MASTERS"])
    assert said() is None                                              # somebody looks after it: one voice at a time
    monkeypatch.undo()
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data")), monkeypatch.setenv("JXLPHOTO_SETTINGS", "")
    tree_of(t, "_EXPORT/Q/w.tif")
    opened(app, t)
    assert said() == {"k": "auto", "n": 6, "sub": "", "in": 2, "of": 4}
    _, r = go(app, "masters", {"n": 7, "sub": "Q"}, kinds=["tiff"])
    until(lambda: memory.runs())
    assert memory.last_way("masters") == {"n": 7, "sub": "Q"} and memory.last_way("phone") is None
    assert said()["k"] == "auto"                                       # as last time there would be nothing to do here
    tree_of(t, "_EXPORT/Q/new.tif")
    opened(app, t)
    assert said() == {"k": "last", "n": 7, "sub": "Q", "in": 2, "of": 5}
    opened(app, t / "a/x.tif", t / "_EXPORT/P/z.tif")
    assert said() is None                                              # single photos: nobody asked for folders
    for names in (("a/1.tif", "b/2.tif", "c/3.tif", "d/4.tif", "e/5.tif", "f/6.tif", "g/7.tif"), ("TIFF/1.tif", "x/2.tif"), ("_EXPORT/P/1.tif",)):
        shutil.rmtree(t)
        opened(app, tree_of(t, *names))                                # 2, 4: only a guess, so not a word; all in export folders: no choice to make
        auto = app.call("ways", {"task": "masters", "kinds": ["tiff"], "opts": OPTS["masters"], "hint": True})["auto"]
        assert auto == ([7, "P"] if names[0].startswith("_EXPORT") else None), names      # (nor is the guess handed to the page)
        assert said() is None or said()["k"] == "last"
        memory.clear()
        assert said() is None


def test_one_photo_in_an_export_folder(app, tmp_path):
    """Right in it, with nothing between: mode 6, and the words for one."""
    t = tree_of(tmp_path / "T", "a.tif", "b.tif", "x/c.tif", "_EXPORT/d.tif")
    opened(app, t)
    assert app.call("ways", {"task": "masters", "kinds": ["tiff"], "opts": OPTS["masters"], "hint": True})["hint"] == {"k": "auto", "n": 6, "sub": "", "in": 1, "of": 4}


def test_the_proposal_counts_what_lies_there(app, tmp_path):
    """Two of four in the export folder are made already: four lie there all the same."""
    t = tree_of(tmp_path / "T", "a.tif", *(f"_EXPORT/{d}/{d}{n}.tif" for d in "PQ" for n in range(2)))
    opened(app, t)
    go(app, "masters", {"n": 7, "sub": "P"}, kinds=["tiff"])
    until(lambda: memory.runs())
    memory.clear()
    opened(app, t)
    r = app.call("ways", {"task": "masters", "kinds": ["tiff"], "opts": OPTS["masters"], "hint": True})      # (as the page asks: beside TIFFs JXLs are not chosen)
    assert r["auto"] == [6, ""] and r["hint"] == {"k": "auto", "n": 6, "sub": "", "in": 4, "of": 5}


def test_what_is_there_at_another_distance_is_said(app, tmp_path):
    """Lighter ones first, all in one folder; then their masters: the same names, and nothing told them apart."""
    t, out = tree_of(tmp_path / "T", "a.tif", "x/b.tif"), tmp_path / "all"
    tifffile.imwrite(t / "s.tif", picture(5), photometric="rgb", software="SilverFast 8")
    out.mkdir()
    opened(app, t)
    app.flats["light"] = app.flats["masters"] = str(out)
    q = {"task": "light", "kinds": ["tiff"], "opts": {**convert.DEFAULTS["light"], "e": 1}, "way": {"n": 2}}
    p = app.call("plan", q)
    app.call("run", {**q, "seen": p["sign"]})
    app.run.wait(60)
    assert len(app.run.ok) == 3 and not p["there_d"]
    of = lambda **k: app.call("plan", {"task": "masters", "kinds": ["tiff"], "opts": {**OPTS["masters"], **k}, "way": {"n": 2}})
    p = of()
    assert (p["todo"], p["exists_n"]) == (0, 3) and p["there_d"] == [[1.0, 2]]      # (the scan is without loss in both)
    assert of(d=1)["there_d"] == []
    (out / "a.jxl").unlink(), (out / "b.jxl").unlink(), (out / "s.jxl").unlink()
    go(app, "masters", {"n": 2}, kinds=["tiff"])
    assert of()["there_d"] == [] and dict(map(reversed, of(d=0)["there_d"])) == {2: 0.1}


def test_one_that_another_window_made_meanwhile_did_not_fail(app, tmp_path, monkeypatch):
    t = tree_of(tmp_path / "T", "a.tif")
    opened(app, t)
    real = engine.Serve.job

    def job(self, src, out):
        r = real(self, src, out)
        return {**r, "exit": 1, "error": "[1/1] ERROR | a.tif | REFUSED to write a.jxl: a file appeared at the output path after this run planned it"}
    monkeypatch.setattr(engine.Serve, "job", job)
    _, r = go(app, "masters", {"n": 3, "sub": ""}, kinds=["tiff"])
    assert (r["ok"], r["failed_n"], r["skipped_n"]) == (0, 0, 1)
    monkeypatch.setattr(engine.Serve, "job", lambda self, src, out: {**real(self, src, out), "exit": 1, "error": "something else"})
    (t / "JXL_16bits" / "a.jxl").unlink()
    _, r = go(app, "masters", {"n": 3, "sub": ""}, kinds=["tiff"])
    assert (r["ok"], r["failed_n"], r["skipped_n"]) == (0, 1, 0)


def test_history_names_the_folders(app, tmp_path):
    t = tree_of(tmp_path / "T", *(f"{d}/x{d}.tif" for d in "abcde"))
    opened(app, t)
    go(app, "masters", {"n": 3, "sub": ""}, kinds=["tiff"])
    until(lambda: memory.runs())
    r = memory.runs()[-1]
    assert r["way"] == {"n": 3, "sub": ""} and r["folders_n"] == 5 and r["folders"] == [str(t / d / "JXL_16bits") for d in "abc"] and r["folder"] == str(t)
    assert app.make.public()["offer"] == {"name": "T", "k": "masters", "list": True}


def test_keep_it_up_to_date_is_for_the_new_folder_beside(app, tmp_path):
    """A mode may put all into one folder outside of the photos too: that is no routine's, but a folder list's (lists.py)."""
    opened(app, tree_of(tmp_path / "T", "x.tif", "y.tif"))
    go(app, "masters", {"n": 5, "sub": ""}, kinds=["tiff"])
    assert app.run.plan.out == str(tmp_path / "JXL_16bits") and app.make.public()["offer"] == {"name": "T", "k": "masters", "list": True}
    opened(app, tree_of(tmp_path / "U", "x.tif"))
    go(app, "masters", None, kinds=["tiff"])
    assert app.make.public()["offer"] == {"name": "U", "k": "masters"}


@pytest.mark.parametrize("opts,task", [({"format": "jpeg", "icc": "srgb"}, "export_jpeg"), ({"format": "jxl", "icc": "own"}, "derive_jxl"), ({"format": "png", "icc": "srgb"}, ""), ({"format": "jpeg", "icc": "adobe"}, ""), ({"format": "jxl", "icc": "file:x"}, "")])
def test_a_list_is_offered_only_for_what_a_list_can_make(opts, task):
    """The choices of "More options" that no folder list has: the list would make something else."""
    from types import SimpleNamespace as N
    from gui import make
    assert make.list_task(N(task="light", opts=opts, items=[N(kind="jxl")])) == task


def test_the_menu_opens_in_a_console_of_its_own(app, monkeypatch, tmp_path):
    from gui import others
    got = []
    monkeypatch.setattr(ways.subprocess, "Popen", lambda c, **k: got.append((c, k)))
    assert app.call("menu", {}) == {}
    (c, k), = got
    assert c == paths.menu_command() and Path(c[-1]).name == "jxl_photo.py" and k["creationflags"] == subprocess.CREATE_NEW_CONSOLE
    assert not [x for x in k["env"] if x.startswith("JXLGUI_")] and k["env"]["PATH"] == os.environ["PATH"]
    assert others.scripts_around(str(tmp_path), [(4, c)]) is False                        # (it writes nothing itself; what it starts is seen)
    monkeypatch.setattr(paths, "menu_command", lambda: [str(tmp_path / "gone.exe")])
    with pytest.raises(calls.Problem, match="way.no_menu"):
        app.call("menu", {})
