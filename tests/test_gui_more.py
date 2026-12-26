"""The smaller choices of Convert (gui/convert.py: steps; profiles.py, beside.py): each beside
what the scripts themselves make with the same words.

  PNG        from TIFF, PNG, JPEG, JXL, 8 or 16 bits; sRGB, Adobe RGB, its own, a profile file
             a PNG of a PNG in 0 and 8       not offered, or that photo is left out: it would have its name
             a PNG copy that lies there      is no photo to convert once more
             its room                        said before, at the most; asked again before each photo
  TIFF back  16 bits (8 of a master that has 8), or 8; ZIP, LZW, none; nothing chosen: as the scripts' settings say
  colours    a file is none, for grey, for inks, a scanner's: said at the choice, nothing is kept
             cut, or damaged in its middle   said too: its length, and a small picture is converted into it
             the file went or changed since, or was kept by an earlier version and is cut: nothing begins,
             never other colours in silence; the same file chosen again mends the kept one
             a JPEG "as it is"               not to be had, whatever the page sends
  scans      nothing chosen: as the settings say (0); a distance: that one, for scans alone; it is said
             while the scans are still being looked for, whoever chose it, and also when nobody knows yet
  beside     a JXL that keeps all: nothing; picture or data left out: the original beside it;
             somebody's file of that name: stays, and it is said; no room: said; in 0, 3, 4, 8: not done;
             the copy is no photo of its own afterwards; a routine is not offered for such a run
"""
import shutil
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
tifffile = pytest.importorskip("tifffile")
imagecodecs = pytest.importorskip("imagecodecs")

from gui import begun, beside, calls, colours, convert, engine, imaging as im, make, memory, paths, profiles, ways  # noqa: E402
from test_gui_light import noisy  # noqa: E402
from test_gui_ways import FLAT, NAME, WIDE, always_four, app, files, go, opened, photos, picture, run, tags  # noqa: E402, F401

pytestmark = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool", "magick"))), reason="needs the tools")


def look(f):
    """(the numbers of a picture, its profile)."""
    f = Path(f)
    if f.suffix == ".png":
        from PIL import Image
        with Image.open(f) as i:
            icc = i.info.get("icc_profile")
        return imagecodecs.png_decode(f.read_bytes()), icc
    if f.suffix == ".tif":
        with tifffile.TiffFile(f) as t:
            p = t.pages[0]
            return p.asarray(), p.tags[34675].value if 34675 in p.tags else None
    if f.suffix == ".jpg":
        from PIL import Image
        with Image.open(f) as i:
            return np.array(i), i.info.get("icc_profile")
    x = im.read_jxl(f, paths.tool("djxl"))
    return x.a, x.icc


def alike(a, b):
    x, y = look(a), look(b)
    return x[0].dtype == y[0].dtype and np.array_equal(x[0], y[0]) and x[1] == y[1]


# --- PNG ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("n", range(9))
def test_pngs_beside_one_plain_run(app, photos, tmp_path, n):  # noqa: F811
    t, ref = tmp_path / "l" / NAME, tmp_path / "r" / NAME
    shutil.copytree(photos, t), shutil.copytree(photos, ref)
    bits, before = (8, 16)[n % 2], files(t)
    sub = "JXL16" if n == 7 else ""
    run(engine.TRANSCODER, ref, *([ref.parent / FLAT] if n == 2 else []), "--mode", n, *(["--export-subfolder", sub] if n == 7 else []), "--force-convert", "--decode", "--format", "png", "--to-srgb", "--bit-depth", bits)
    want = {k for k in files(ref.parent) if k.removeprefix(NAME + "/") not in before and not k.endswith(".txt")}
    opened(app, t)
    app.shell.pick_folder = lambda title: str(t.parent / FLAT)
    if n == 2:
        app.call("out", {"task": "srgb", "way": 2})
    p, r = go(app, "srgb", {"n": n, "sub": sub}, kinds=["jxl"], opts={"format": "png", "bits": bits})
    got = {k for k in files(t.parent) if k.removeprefix(NAME + "/") not in before and not k.endswith(".txt")}
    assert got == want and got and all(k.endswith(".png") for k in got) and r["failed_n"] == 0
    for k in got:
        assert alike(t.parent / k, ref.parent / k), k
        assert look(t.parent / k)[0].dtype == (np.uint8 if bits == 8 else np.uint16)
    assert {k: files(t)[k] for k in before} == before
    x, y = tags(t.parent), tags(ref.parent)
    for k in (k for k in got if k in x):
        assert x[k] == y[k], k


def test_a_png_of_every_kind_of_photo(app, photos, tmp_path):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    for a, b in (("top.tif", "a.tif"), ("pics/q.png", "b.png"), ("top2.jpg", "c.jpg"), ("JXL/m0.jxl", "d.jxl"), ("packed.jxl", "e.jxl"), ("TIFF/deep/grey.tif", "g.tif")):
        shutil.copy(photos / a, t / b)
    opened(app, t)
    p, r = go(app, "phone", None, kinds=["tiff", "png", "jpeg", "jxl"], opts={"format": "png", "bits": 16, "long": 0, "sharpen": "none", "icc": "own"})
    out = Path(r["folder"])
    assert r["ok"] == 6 and sorted(f.name for f in out.glob("*")) == ["a.png", "b.png", "c.png", "d.png", "e.png", "g.png"]
    # Its own colours, and in 16 bits nothing is lost of a TIFF.
    assert np.array_equal(look(out / "a.png")[0], look(t / "a.tif")[0]) and im.icc_name(look(out / "a.png")[1]) == im.icc_name(WIDE)
    assert np.array_equal(look(out / "g.png")[0], look(t / "g.tif")[0])
    assert np.array_equal(look(out / "b.png")[0] >> 8, look(t / "b.png")[0])
    # The room: never less than what it took.
    assert p["need"] >= sum(f.stat().st_size for f in out.glob("*.png")) and p["need"] < 60 << 20
    assert app.run.plan.need(app.run.plan.todo[0][0]) == int(120 * 90 * 6 * 1.03) + (1 << 20)


def test_a_png_never_takes_the_name_of_a_png(app, photos, tmp_path):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    shutil.copy(photos / "pics/q.png", t / "q.png"), shutil.copy(photos / "top.tif", t / "a.tif")
    was = files(t)
    opened(app, t)
    assert ways.cannot("srgb", {"format": "png"}, ["png"]) == dict.fromkeys((0, 8), "way.no.copy_jpeg") and ways.cannot("srgb", {"format": "png"}, ["jpeg"]) == {}
    with pytest.raises(calls.Problem, match="way.no.copy_jpeg"):
        go(app, "srgb", {"n": 0}, kinds=["png"], opts={"format": "png"})
    p, r = go(app, "srgb", {"n": 8}, kinds=["png", "tiff"], opts={"format": "png"})
    assert [(x["why"], x["n"]) for x in p["left"]] == [("own_name", 1)] and r["ok"] == 1
    assert {k: files(t)[k] for k in was} == was and (t / "a.png").is_file()
    # What was made is a copy, and no photo to convert once more.
    opened(app, t)
    p, _ = go(app, "masters", None, kinds=["png", "tiff"], opts={"verify": False, "e": 1})
    assert p["todo"] == 2 and p["clash_n"] == 0


@pytest.mark.parametrize("n,where", [(3, "sub"), (8, "")])
def test_pngs_that_lie_there_are_left_out(app, photos, tmp_path, n, where):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    shutil.copy(photos / "top2.jpg", t / "c.jpg")
    opened(app, t)
    go(app, "phone", {"n": n}, kinds=["jpeg"], opts={"format": "png", "bits": 8, "long": 0, "sharpen": "none"})
    assert len(list(t.rglob("*.png"))) == 1
    opened(app, t)
    p = app.call("plan", {"task": "masters", "kinds": ["jpeg", "png"], "opts": {}})
    assert p["todo"] == 1 and p["clash_n"] == 0 and app.run.plan is not None
    assert app.col.public()["items"][[i.kind for i in app.col.items].index("png")]["from"] is not None


def test_no_room_for_a_png(app, photos, tmp_path, monkeypatch):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    shutil.copy(photos / "JXL/m0.jxl", t / "d.jxl")
    opened(app, t)
    monkeypatch.setattr(convert, "room", lambda f: 200 << 20)
    p, r = go(app, "srgb", None, kinds=["jxl"], opts={"format": "png"})
    assert r["ok"] == 0 and r["failed_n"] == 1 and "no space left" in r["failed"][0]["why"] and not list(Path(r["folder"]).glob("*"))


# --- the TIFF back ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("bits,pack", [(0, ""), (16, "lzw"), (8, "none"), (8, "zip"), (0, "none")])
def test_tiffs_back(app, photos, tmp_path, bits, pack):  # noqa: F811
    t, ref = tmp_path / "l", tmp_path / "ref"
    t.mkdir()
    shutil.copy(photos / "top.tif", t / "a.tif"), shutil.copy(photos / "TIFF/deep/scan.tif", t / "scan.tif"), shutil.copy(photos / "_EXPORT/Print/sub/eight.tif", t / "eight.tif")
    run(engine.ENCODER, t, t / "x", "--mode", 0, "--distance", 0, "--effort", 1)
    run(engine.DECODER, t / "x", ref, "--mode", 0, *(["--depth", bits] if bits else []), *(["--compression", pack] if pack else []))
    opened(app, t / "x")
    p, r = go(app, "tiff", None, kinds=["jxl"], opts={"bits": bits, "pack": pack})
    out = Path(r["folder"])
    assert r["ok"] == 3 and r["failed_n"] == 0 and sorted(f.name for f in out.glob("*.tif")) == ["a.tif", "eight.tif", "scan.tif"]
    for f in out.glob("*.tif"):
        with tifffile.TiffFile(f) as x, tifffile.TiffFile(ref / f.name) as y:
            assert len(x.pages) == len(y.pages)
            for a, b in zip(x.pages, y.pages):
                assert np.array_equal(a.asarray(), b.asarray()) and a.dtype == b.dtype and a.compression == b.compression, f.name
            assert x.pages[0].dtype == np.dtype(np.uint8 if bits == 8 or f.stem == "eight" else np.uint16)
            assert int(x.pages[0].compression) in {"": (8, 32946), "zip": (8, 32946), "lzw": (5,), "none": (1,)}[pack]
    assert p["tiff"]["need"] >= sum(f.stat().st_size for f in out.glob("*.tif")) - (1 << 20) * 2


def test_the_words_of_the_decoder():
    assert engine.decoder_opts() == ["--mode", "0", "--workers", "1"]                       # nothing chosen, nothing said
    assert convert.clean_options("tiff", {"bits": 12, "pack": "--overwrite"})["bits"] == 0 and convert.clean_options("tiff", {"pack": "--overwrite"})["pack"] == ""


# --- colours ----------------------------------------------------------------------------------------------

def profile(kind="RGB ", extra=(), drop=()):
    """A small profile: of WIDE's numbers, another colour space in its header, more tags."""
    data = imagecodecs.cms_profile("rgb", whitepoint=[0.3457, 0.3585], gamma=1.8, primaries=[0.7347, 0.2653, 0.1596, 0.8404, 0.0366, 0.0001])
    n = struct.unpack(">I", data[128:132])[0]
    tags = [(data[132 + 12 * i:136 + 12 * i], *struct.unpack(">II", data[136 + 12 * i:144 + 12 * i])) for i in range(n)]
    body = [(k, data[o:o + s]) for k, o, s in tags if k not in drop] + [(k, b) for k, b in extra]
    at, table, out = 132 + 12 * len(body), b"", b""
    for k, b in body:
        table += k + struct.pack(">II", at + len(out), len(b))
        out += b + b"\0" * (-len(b) % 4)
    head = bytearray(data[:128])
    head[16:20] = kind.encode()
    full = bytes(head) + struct.pack(">I", len(body)) + table + out
    return struct.pack(">I", len(full)) + full[4:]


# A table that changes nothing, 2 points for each colour: what a scanner's profile has.
TABLE = b"mft2" + b"\0" * 4 + bytes([3, 3, 2, 0]) + b"".join(struct.pack(">i", 65536 if i % 4 == 0 else 0) for i in range(9)) + struct.pack(">HH", 2, 2) + \
    struct.pack(">HH", 0, 65535) * 3 + b"".join(struct.pack(">HHH", r, g, b) for r in (0, 65535) for g in (0, 65535) for b in (0, 65535)) + struct.pack(">HH", 0, 65535) * 3
SCANNER = profile(extra=[(b"A2B0", TABLE)])


def chosen(app, tmp_path, data, name="Lab Papier – 1.icc"):  # noqa: F811
    f = tmp_path / name
    f.write_bytes(data)
    app.shell.pick_files = lambda title, kind="files": [str(f)] if kind == "icc" else pytest.fail(kind)
    return app.call("profile", {"title": "x"})


def broken(*tags):
    """A whole file by its length, with nothing of use in these tags."""
    return profile(drop=tags, extra=[(k, b"junkjunk" * 4) for k in tags])


@pytest.mark.parametrize("data,why", [(b"no profile" * 40, "prof.icc"), (profile("GRAY"), "prof.rgb"), (profile("CMYK"), "prof.rgb"), (SCANNER, "prof.a2b"), (b"", "prof.icc"),
                                      (profile()[:-40], "prof.cut"), (profile()[:len(profile()) // 2], "prof.cut"), (profile()[:128], "prof.cut"), (profile() + b"more", "prof.cut"),
                                      (profile(extra=[(b"zzzz", b"text" * 100)])[:-40], "prof.cut"),      # cut in a tag that no conversion reads
                                      (broken(b"rTRC", b"gTRC", b"bTRC"), "prof.cut"), (broken(b"rXYZ"), "prof.cut"), (profile(drop=(b"gTRC",)), "prof.cut")])
def test_what_no_copy_can_be_made_in_is_said_at_the_choice(app, tmp_path, data, why):  # noqa: F811
    with pytest.raises(calls.Problem) as e:
        chosen(app, tmp_path, data)
    assert e.value.key == why and not [f for f in profiles.home().rglob("*") if f.is_file()]


@pytest.mark.parametrize("fmt", ["jpeg", "jxl", "png"])
@pytest.mark.parametrize("which", ["adobe", "file"])
def test_copies_in_other_colours(app, photos, tmp_path, fmt, which):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    tifffile.imwrite(t / "a.tif", noisy(), photometric="rgb", software="Capture One", iccprofile=WIDE)
    run(engine.ENCODER, t / "a.tif", tmp_path / "x", "--mode", 0, "--distance", 0, "--effort", 1)
    shutil.copy(tmp_path / "x" / "a.jxl", t / "d.jxl"), shutil.copy(photos / "top2.jpg", t / "c.jpg")
    mine = profile()
    icc = "adobe" if which == "adobe" else chosen(app, tmp_path, mine)["icc"]
    assert which == "adobe" or profiles.name(icc) == "Lab Papier – 1"
    (tmp_path / "Lab Papier – 1.icc").unlink(missing_ok=True)                                  # from here on the kept one counts
    opened(app, t)
    o = {"format": fmt, "icc": icc, "long": 320, "sharpen": "screen", "quality": 90, "d": 1, "e": 3, "bits": 16}
    p, r = go(app, "phone", None, kinds=["tiff", "jxl", "jpeg"], opts=o)
    assert r["ok"] == 3 and r["failed_n"] == 0 and p["profile"] == ("" if which == "adobe" else "Lab Papier – 1")
    out, ref = Path(r["folder"]), tmp_path / "ref"
    ref.mkdir()
    space = "AdobeRGB" if which == "adobe" else profiles.path(icc)
    if fmt == "jxl":
        run(engine.RECOMPRESSOR, t / "d.jxl", ref, "--mode", 0, "--distance", 1, "--effort", 3, "--output-icc", space, "--resize-long", 320, "--sharpen", "screen", "--no-preflight")
    else:
        run(engine.TRANSCODER, t / "d.jxl", ref, "--mode", 0, "--force-convert", "--decode", "--format", fmt, "--icc-profile", space, "--resize-long", 320, "--sharpen", "screen", *(["--quality", 90] if fmt == "jpeg" else ["--bit-depth", 16]))
    end = ways.ENDS[fmt]
    assert max(look(out / f"a{end}")[0].shape) == 320
    assert alike(out / f"d{end}", ref / f"d{end}")
    for f in out.glob("*" + end):
        icc_in = look(f)[1]
        assert colours.of_icc(icc_in)[0] == ("Adobe RGB" if which == "adobe" else "ProPhoto") and (which == "adobe" or fmt == "jxl" or icc_in == mine), f.name


def test_a_profile_that_went_starts_nothing(app, photos, tmp_path):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    shutil.copy(photos / "JXL/m0.jxl", t / "d.jxl")
    icc = chosen(app, tmp_path, profile())["icc"]
    opened(app, t)
    q = {"task": "phone", "kinds": ["jxl"], "opts": {"icc": icc, "format": "jpeg"}}
    p = app.call("plan", q)
    f = Path(profiles.path(icc))
    f.write_bytes(f.read_bytes()[:-1] + b"\1")                                                    # other bytes under its name
    for ask in (lambda: app.call("plan", q), lambda: app.call("run", {**q, "seen": p["sign"]})):
        with pytest.raises(calls.Problem, match="prof.gone"):
            ask()
    assert not app.run and not list(tmp_path.rglob("*.jpg"))
    assert convert.clean_options("phone", {"icc": "file:../../x"})["icc"] == "srgb"
    assert convert.clean_options("phone", {"icc": "own", "format": "jpeg"})["icc"] == "srgb" and convert.clean_options("light", {"icc": "own", "format": "png"})["icc"] == "own"


def test_a_cut_profile_of_an_earlier_version(app, photos, tmp_path):  # noqa: F811
    """It is among the kept ones, and its bytes are what they were: looked at again before it is used."""
    t = tmp_path / "l"
    t.mkdir()
    shutil.copy(photos / "JXL/m0.jxl", t / "d.jxl")
    import hashlib
    data = profile()[:-40]
    icc = "file:" + hashlib.sha1(data).hexdigest()
    (profiles.home() / icc[5:]).mkdir(parents=True)
    (profiles.home() / icc[5:] / "Old.icc").write_bytes(data)
    opened(app, t)
    q = {"task": "phone", "kinds": ["jxl"], "opts": {"icc": icc, "format": "png"}}
    for name in ("plan", "command", "run"):
        with pytest.raises(calls.Problem, match="prof.damaged"):
            app.call(name, q)
    assert not app.run and not list(tmp_path.rglob("*.png"))


def test_chosen_again_the_kept_one_is_mended_and_any_ending_will_do(app, tmp_path):  # noqa: F811
    data = profile()
    icc = chosen(app, tmp_path, data)["icc"]
    Path(profiles.path(icc)).write_bytes(b"x" * 500)
    with pytest.raises(calls.Problem, match="prof.gone"):
        profiles.path(icc)
    assert chosen(app, tmp_path, data)["icc"] == icc and Path(profiles.path(icc)).read_bytes() == data
    other = profile(extra=[(b"zzzz", b"1234")])
    r = chosen(app, tmp_path, other, "Lab.profile")
    assert r["name"] == "Lab.profile" and Path(profiles.path(r["icc"])).read_bytes() == other


def test_nobody_can_say_is_no_word_against_the_profile(app, tmp_path, monkeypatch):  # noqa: F811
    """No answer is not "damaged", and it is asked again."""
    f, real = tmp_path / "a.icc", engine.probe.ask
    data = profile(extra=[(b"yyyy", b"1234")])
    monkeypatch.setattr(engine.probe, "ask", lambda **q: (_ for _ in ()).throw(RuntimeError("no")) if q["op"] == "target" else real(**q))
    with pytest.raises(calls.Problem, match="prof.unread"):
        chosen(app, tmp_path, data, f.name)
    monkeypatch.undo()
    monkeypatch.setenv("JXLGUI_DATA", str(tmp_path / "data"))
    assert profiles.path(chosen(app, tmp_path, data, f.name)["icc"])


def test_a_scanners_profile_in_its_own_colours(app, tmp_path):  # noqa: F811
    """It can only be read: a JPEG or a PNG compressed in it can't be measured. Said before, not after a failure."""
    from PIL import Image
    t = tmp_path / "l"
    t.mkdir()
    a = (noisy() >> 8).astype(np.uint8)
    Image.fromarray(a).save(t / "s.jpg", quality=95, icc_profile=SCANNER), Image.fromarray(a).save(t / "s2.png", icc_profile=SCANNER), Image.fromarray(a).save(t / "good.jpg", quality=95, icc_profile=profile())
    opened(app, t)
    whole, small = {"format": "jxl", "icc": "own", "long": 0, "sharpen": "none", "d": 1, "e": 3}, {"long": 320}
    said = lambda o: {x["name"]: x["why"] for x in app.call("plan", {"task": "phone", "kinds": ["jpeg", "png"], "opts": o})["notfor"]}
    assert said(whole) == {"s.jpg": "why.one_way", "s2.png": "why.one_way"} and said({**whole, **small}) == {"s2.png": "why.one_way"}
    assert said({**whole, "icc": "srgb"}) == said({**whole, "format": "png"}) == {}
    _, r = go(app, "phone", None, kinds=["jpeg", "png"], opts=whole)
    assert (r["ok"], r["failed_n"]) == (1, 0) and not list(tmp_path.rglob("*error*"))


# --- film scans -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("scan", [None, 0, 0.1, 0.5])
def test_the_distance_of_film_scans(app, photos, tmp_path, scan):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    tifffile.imwrite(t / "scan.tif", picture(7), photometric="rgb", software="SilverFast 8")
    shutil.copy(photos / "top.tif", t / "photo.tif"), shutil.copy(photos / "_EXPORT/Print/sub/eight.tif", t / "eight.tif")
    opened(app, t)
    p, r = go(app, "masters", None, kinds=["tiff"], opts={"d": 0.2, "scan": scan, "e": 3, "verify": True})
    assert r["ok"] == 3 and p["scans"] == {"n": 1, "guess": False, "d": scan or 0, "chosen": scan is not None}
    s = {f.stem: engine.probe.ask(op="what", file=str(f))["distance"] for f in Path(r["folder"]).glob("*.jxl")}
    assert s == {"scan": scan or 0, "photo": 0.2, "eight": 0.2}
    assert r["above"] == 2 + (scan == 0.5)                                                   # made above 0.1: copies, not masters
    assert ("--scan-distance" in engine.encoder_opts(0.1, 7)) is False
    # Done again at another distance: what is there stays, and it is said at which.
    p = app.call("plan", {"task": "masters", "kinds": ["tiff"], "opts": {"d": 0.2, "scan": 0.3, "e": 3}})
    assert p["there_d"] == [[scan or 0, 1]]
    # A routine keeps scans as the settings have them: not offered after such a run.
    assert bool(make.offer(app)) is (not scan)


@pytest.mark.parametrize("d,scan,settings,said", [(0, 0.5, 0, True), (0, None, 0, False), (0, 0, 0, False), (0.1, None, 0, True), (0, None, 0.5, True), (0, None, None, False), (0, None, "?", True), (0, 0.5, "?", True)])
def test_scans_are_spoken_of_while_they_are_looked_for(app, photos, tmp_path, d, scan, settings, said):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    tifffile.imwrite(t / "scan.tif", picture(7), photometric="rgb", software="SilverFast 8")
    opened(app, t)
    app.about = None if settings == "?" else {**app.about, "scan_distance": settings}
    app.col.done = False
    try:
        assert app.call("plan", {"task": "masters", "kinds": ["tiff"], "opts": {"d": d, "scan": scan}})["looking"] is said
    finally:
        app.col.done = True


# --- the original beside ------------------------------------------------------------------------------------

def layered(f, seed=1):
    """A photo with layers of Photoshop: the scripts name them as left out of the JXL."""
    raw = b"Adobe Photoshop Document Data Block\0" + b"MIB8ryaL" + struct.pack("<I", 4) + b"\0" * 4
    tifffile.imwrite(f, picture(seed), photometric="rgb", software="Capture One", iccprofile=WIDE, extratags=[(37724, 7, len(raw), raw, True)])


def test_the_original_goes_beside_a_jxl_that_could_not_keep_all(app, photos, tmp_path):  # noqa: F811
    t = tmp_path / "l"
    (t / "in").mkdir(parents=True)
    layered(t / "in" / "layers.tif"), layered(t / "taken.tif", 2), shutil.copy(photos / "top.tif", t / "whole.tif")
    was = files(t)
    opened(app, t)
    out = tmp_path / "l - JXL masters"
    out.mkdir()
    (out / "taken.tif").write_bytes(b"somebody's")
    p, r = go(app, "masters", None, kinds=["tiff"], opts={"d": 0.1, "e": 1, "verify": False, "beside": True})
    assert r["ok"] == 3 and r["failed_n"] == 0 and p["opts"]["beside"] is True
    b = r["beside"]
    assert (b["n"], b["not_n"], [x["name"] for x in b["rows"]], [x["name"] for x in b["not"]]) == (1, 1, ["layers.tif"], ["taken.tif"]) and b["bytes"] == (t / "in" / "layers.tif").stat().st_size
    assert (out / "in" / "layers.tif").read_bytes() == was["in/layers.tif"][0] and (out / "taken.tif").read_bytes() == b"somebody's" and not (out / "whole.tif").exists()
    assert files(t) == was
    h = memory.runs()[-1]
    assert h["beside"] == 1 and [i["key"] for i in h["items"] if i["key"]] == ["res.beside_not_sent"]
    assert make.offer(app) is None                                                                # a routine copies nothing
    assert not list(out.rglob("*.tmp")) and not list(out.rglob("*.lock"))
    # The copy is no photo of its own as long as its photo is open too.
    opened(app, tmp_path)
    assert {i.name: i.id in __import__("gui.results").results.of(app.col) for i in app.col.items if i.kind == "tiff" and "masters" in i.path} == {"layers.tif": True, "taken.tif": False}


def test_off_at_first_and_where_it_is_not_done(app, photos, tmp_path):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    layered(t / "a.tif")
    opened(app, t)
    assert convert.DEFAULTS["masters"]["beside"] is convert.DEFAULTS["pack"]["beside"] is False
    for n in (0, 3, 4, 8):
        p = app.call("plan", {"task": "masters", "kinds": ["tiff"], "opts": {"beside": True}, "way": {"n": n}})
        assert p["opts"]["beside"] is False and p["beside_no"], n
    p, r = go(app, "masters", None, kinds=["tiff"], opts={"d": 0, "e": 1, "verify": False})
    assert r["beside"] is None and [f.name for f in Path(r["folder"]).rglob("*.tif")] == []


def test_no_room_and_stop_now(app, tmp_path, monkeypatch):  # noqa: F811
    t = tmp_path / "l"
    t.mkdir()
    layered(t / "a.tif")
    opened(app, t)
    monkeypatch.setattr(convert, "room", lambda f: 1 << 20)
    _, r = go(app, "masters", None, kinds=["tiff"], opts={"d": 0, "e": 1, "verify": False, "beside": True})
    assert r["ok"] == 1 and [(x["state"], x["why"]) for x in r["beside"]["not"]] == [("not_sent", "no space left")]
    monkeypatch.undo()
    s = beside.Sender()
    s.end()
    s.send(app.col.items[0], str(tmp_path))
    assert s.public()["not"][0]["state"] == "ended" and not (tmp_path / "a.tif").exists() and s.probe is None


def test_killed_while_the_original_is_copied(app, tmp_path, monkeypatch):  # noqa: F811
    """No half of it under its name, the photo untouched, and what is left goes with the next sweep."""
    import threading
    import time
    out, f = tmp_path / "out", tmp_path / "big.tif"
    out.mkdir()
    with open(f, "wb") as x:
        for n in range(700):
            x.write(bytes([n % 251]) * (1 << 20))
    was = f.stat()
    it = type("I", (), {"path": str(f), "name": f.name, "size": was.st_size, "id": "1", "rel": ""})()
    note, s = begun.Note(), beside.Sender()
    note.begin(str(out), ["big.jxl"])
    engine.probe.ask(op="about")
    t = threading.Thread(target=s.send, args=(it, str(out)))
    t.start()
    end = time.time() + 60
    while not list(out.glob("*.tmp")):
        assert time.time() < end and t.is_alive()
        time.sleep(0.002)
    s.end()
    t.join(30)
    assert not t.is_alive() and s.public()["not"][0]["state"] == "ended" and not (out / "big.tif").exists()
    assert (f.stat().st_size, f.stat().st_mtime_ns) == (was.st_size, was.st_mtime_ns)
    note.close()
    monkeypatch.setattr(begun.others, "scripts_around", lambda *a: False)      # (other scripts at work on this computer put the sweep off)
    begun.sweep([str(out)])
    assert [x.name for x in out.iterdir() if x.suffix != ".lock"] == []
