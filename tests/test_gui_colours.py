"""Which colours a photo is in (gui/colours.py, gui/probe.py: colour, colours), and
the lines that say it: in Photos of what was found, in Convert of what the new files
will be in.

  what a file says                              the page
  a profile, whatever it calls itself           its space: ProPhoto, sRGB, Adobe RGB; else its own name
  a JXL of jxl-photo, at any distance           the photo's own profile, from its notes
  a JXL without them, colours in the header     their name
  a JXL with a packed profile                   being read, then its name
  none (TIFF, JPEG, PNG)                        no profile
  one that can't be read or named               unknown profile, never "no profile"
"""
import ctypes
import json
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
tifffile = pytest.importorskip("tifffile")
imagecodecs = pytest.importorskip("imagecodecs")

from gui import colours, engine, imaging as im, library, paths, shell  # noqa: E402
from gui.dev import drive  # noqa: E402

needs = pytest.mark.skipif(not all(map(paths.tool, ("cjxl", "djxl", "exiftool"))), reason="needs the tools")
browser = pytest.mark.skipif(not shell.EdgeShell.find_browser(), reason="needs Edge")

D50, D65 = [0.3457, 0.3585], [0.3127, 0.3290]
SPACES = {"ProPhoto": (D50, [0.7347, 0.2653, 0.1596, 0.8404, 0.0366, 0.0001]), "Adobe RGB": (D65, [0.64, 0.33, 0.21, 0.71, 0.15, 0.06]),
          "sRGB": (D65, [0.64, 0.33, 0.30, 0.60, 0.15, 0.06]), "Display P3": (D65, [0.68, 0.32, 0.265, 0.69, 0.15, 0.06])}


FIX = lambda *v: struct.pack(f">{len(v)}i", *(round(x * 65536) for x in v))
SCREEN = b"para\0\0\0\0\0\3\0\0" + FIX(2.4, 1 / 1.055, .055 / 1.055, 1 / 12.92, .04045)      # sRGB's curve
GAMMA = lambda g: b"curv\0\0\0\0" + struct.pack(">IH", 1, round(g * 256))
CURVES = {"ProPhoto": GAMMA(1.8), "Adobe RGB": GAMMA(563 / 256), "sRGB": SCREEN, "Display P3": SCREEN}


def by_hand(name, xyz, *curves, space=b"RGB "):
    """A whole profile: what it calls itself, its red, green and blue, one curve or three."""
    text = name.encode("latin-1") + b"\0"
    xyz_ = lambda v: b"XYZ \0\0\0\0" + (struct.pack(">3i", *v) if all(isinstance(x, int) for x in v) else FIX(*v))
    tags = [(b"desc", b"desc\0\0\0\0" + struct.pack(">I", len(text)) + text + bytes(78)), (b"wtpt", xyz_((.9642, 1.0, .8249))), (b"cprt", b"text\0\0\0\0none\0")]
    if xyz:
        tags += [(k, xyz_(v)) for k, v in zip((b"rXYZ", b"gXYZ", b"bXYZ"), xyz)] + list(zip((b"rTRC", b"gTRC", b"bTRC"), curves * 3 if len(curves) == 1 else curves))
    at, table, body = 132 + 12 * len(tags), b"", b""
    for k, d in tags:
        table, body = table + struct.pack(">4sII", k, at + len(body), len(d)), body + d + bytes(-len(d) % 4)
    size = at + len(body)
    head = struct.pack(">I4sI4s4s4s", size, b"none", 0x02400000, b"mntr", space, b"XYZ ") + bytes(12) + b"acspMSFT" + bytes(24) + struct.pack(">3i", 63190, 65536, 54061) + bytes(48)
    return head + struct.pack(">I", len(tags)) + table + body


def icc(name, gamma=None, own=""):
    """A profile of this space; gamma: with another curve than its own."""
    m = colours.matrix(*SPACES[name])
    return by_hand(own or f"by hand {name}", [m[:3], m[3:6], m[6:]], GAMMA(gamma) if gamma else CURVES[name])


GREY = imagecodecs.cms_profile("gray", whitepoint=D50, gamma=2.2)


def picture(shape=(96, 128, 3), seed=1):
    y, x = np.mgrid[0:shape[0], 0:shape[1]]
    a = np.stack([x * 400, y * 500, (x + y) * 200 + seed * 50], -1).astype(np.uint16)
    return a if len(shape) == 3 else np.ascontiguousarray(a[..., 0])


def until(f, seconds=90):
    end = time.time() + seconds
    while not f():
        assert time.time() < end
        time.sleep(0.01)


# --- names --------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", SPACES)
def test_a_known_space_by_its_numbers_and_its_curve(name):
    """Whatever it calls itself; with another curve it keeps its own whole name."""
    assert colours.of_icc(icc(name)) == colours.of_icc(icc(name, own="some/sRGB elle")) == (name, False)
    for g in (1.0, 1.5, 2.6):
        assert colours.of_icc(icc(name, g)) == (f"by hand {name}", False)
        assert colours.of_icc(icc(name, g, own=name)) == (name + "?", False)      # it calls itself so, and is not
    assert colours.of_icc(imagecodecs.cms_profile("srgb"))[0] == "sRGB" and colours.of_icc(imagecodecs.cms_profile("adobergb"))[0] == "Adobe RGB"


def test_the_one_that_is_meant_with_another_curve():
    """The photos of its owner say ProPhoto-g22 in their names."""
    for n in ("LargeRGB-elle-V4-g22.icc", "LargeRGB-elle-V2-g22"):
        assert colours.of_icc(icc("ProPhoto", 2.2, own=n)) == ("ProPhoto", False)
        assert colours.of_icc(icc("ProPhoto", 1.0, own=n))[0].startswith("LargeRGB") and colours.of_icc(icc("sRGB", 2.2, own=n))[0].startswith("LargeRGB")
    assert colours.of_icc(icc("ProPhoto", 2.2, own="LargeRGB-elle-V4-g10"))[0] == "LargeRGB-elle-V4-g10"


@pytest.mark.parametrize("own,said", [
    ("sRGB IEC61966-2.1", "sRGB IEC61966-2.1"), ("Adobe RGB (1998)", "Adobe RGB (1998)"), ("sRGB", "sRGB?"), ("LS-50 scanner", "LS-50 scanner"),
    ("  two   words ", "two words"), ("x" * 60, "x" * 39 + "…"), ("", "?")])
def test_else_by_its_own_name(own, said):
    """A name proves nothing: here are the numbers of Apple's old screens under each, and none at all."""
    apple = [(.4754, .2446, .0184), (.3397, .6720, .1133), (.1491, .0834, .6932)]
    assert colours.of_icc(by_hand(own, apple, GAMMA(1.8))) == colours.of_icc(by_hand(own, None)) == (said, False)


def test_the_spellings_of_a_curve():
    """A table, a number, a formula: compared as curves."""
    m = colours.matrix(*SPACES["sRGB"])
    xyz = [m[:3], m[3:6], m[6:]]
    table = lambda f, n: b"curv\0\0\0\0" + struct.pack(f">I{n}H", n, *(round(f(i / (n - 1)) * 65535) for i in range(n)))
    curve = colours.SPACES["sRGB"][2]
    for c in (SCREEN, table(curve, 1024), table(curve, 4096), table(curve, 257)):
        assert colours.of_icc(by_hand("X", xyz, c)) == ("sRGB", False)
    straight = (GAMMA(1), b"curv\0\0\0\0" + struct.pack(">I", 0), table(lambda x: x, 2), table(lambda x: x, 1024), b"para\0\0\0\0\0\0\0\0" + FIX(1.0), b"para\0\0\0\0\0\1\0\0" + FIX(1.0, 1.0, 0.0), b"para\0\0\0\0\0\3\0\0" + FIX(1.0, 1.0, 0.0, 1.0, 0.0))
    others = (GAMMA(1.8), GAMMA(2.2), table(lambda x: x ** 2.2, 1024), table(colours.SPACES["Rec. 2020"][2], 1024), b"para\0\0\0\0\0\2\0\0" + FIX(2.2, 1.0, 0.0, 0.1), b"para\0\0\0\0\0\4\0\0" + FIX(2.4, .9479, .0521, .0774, .04045, .1, .1))
    for c in (*straight, *others, b"what\0\0\0\0" + bytes(20)):
        assert colours.of_icc(by_hand("X", xyz, c)) == ("X", False), c[:16]
    assert colours.of_icc(by_hand("X", xyz, SCREEN, GAMMA(1.8), SCREEN)) == ("X", False)      # one of the three is another


def test_the_profiles_of_real_photos():
    """Those of the 37 different ones in the test photos, their long tables thinned out
    (tests/fixtures/gui_profiles.json). LittleCMS computed the same names from the whole ones."""
    import base64
    real = json.loads((ROOT / "tests" / "fixtures" / "gui_profiles.json").read_text("utf-8"))
    assert len(real) == 37
    for r in real:
        if r["tables"]:
            continue
        p = by_hand(r["calls_itself"], [tuple(x) for x in r["xyz"]] if "xyz" in r else None, *map(base64.b64decode, r.get("curves", ())), space=r["space"].ljust(4).encode())
        assert colours.of_icc(p) == (r["name"], r["space"] == "GRAY"), r["calls_itself"]
    names = {r["calls_itself"]: r["name"] for r in real}
    assert names["EPSON  Standard RGB - Gamma 1.8"] == "EPSON Standard RGB - Gamma 1.8" and names["c2"] == names["uRGB"] == names["EPSON  sRGB"] == "sRGB" and names["LargeRGB-elle-V4-g22.icc"] == "ProPhoto"


XY = lambda *v: ("custom", *[tuple((round(abs(x) * 1e6) << 1) - (x < 0) for x in v[i:i + 2]) for i in range(0, len(v), 2)])


@pytest.mark.parametrize("colour,said", [
    ((0, 1, 1, ("tf", 13)), "sRGB"), ((0, 1, 11, ("tf", 13)), "Display P3"), ((0, 1, 9, ("tf", 1)), "Rec. 2020"), ((0, 1, 1, ("tf", 8)), "sRGB, linear"), ((0, 1, 1, ("tf", 1)), "sRGB, Rec. 709"),
    ((0, 1, 1, ("tf", 16)), "sRGB, PQ"), ((0, 1, 9, ("tf", 18)), "Rec. 2020, HLG"), ((0, 1, 1, ("gamma", 5555556)), "sRGB, gamma 1.8"), ((0, 1, 1, ("tf", 2)), "?"), ((0, 10, 1, ("tf", 13)), "?"),
    ((0, XY(*D50), XY(*SPACES["ProPhoto"][1]), ("gamma", 5555556)), "ProPhoto"), ((0, XY(*D50), XY(*SPACES["ProPhoto"][1]), ("gamma", 4545455)), "ProPhoto, gamma 2.2"),
    ((0, 1, XY(*SPACES["Adobe RGB"][1]), ("gamma", 4547070)), "Adobe RGB"), ((0, 1, XY(.7, .3, .2, .7, .1, .1), ("tf", 13)), "?"), ((2, None, None, None), "?"), (None, "?")])
def test_what_a_header_names(colour, said):
    assert colours.of_header(colour) == (said, False)


def test_do_the_notes_and_the_header_agree():
    pro = (0, XY(*D50), XY(*SPACES["ProPhoto"][1]), ("gamma", 5555556))
    assert colours.agrees(icc("ProPhoto"), pro) is True and colours.agrees(icc("sRGB"), (0, 1, 1, ("tf", 13))) is True
    assert colours.agrees(icc("sRGB"), pro) is False and colours.agrees(icc("ProPhoto"), (0, 1, 1, ("tf", 13))) is False and colours.agrees(icc("ProPhoto", 2.2), pro) is False
    assert colours.agrees(by_hand("tables", None), pro) is None and colours.agrees(icc("sRGB"), None) is None


def test_the_profile_of_a_jpeg_wherever_it_stands():
    import io
    seg = lambda k, d: b"\xff" + bytes([k]) + struct.pack(">H", len(d) + 2) + d
    p = icc("Adobe RGB")
    part = lambda n, of, d: seg(0xE2, b"ICC_PROFILE\0" + bytes([n, of]) + d)
    size, end = seg(0xC0, bytes(15)), seg(0xDA, bytes(10)) + b"\x12\x34\xff\xd9"
    ask = lambda *segs: colours.of_jpeg(io.BytesIO(b"\xff\xd8" + b"".join(segs) + end))[0]
    assert ask(seg(0xE0, b"JFIF\0"), part(1, 1, p), size) == ask(size, part(1, 1, p)) == ask(size, b"\xff\xff", part(1, 1, p)[0:]) == "Adobe RGB"      # (behind the picture's size Pillow drops it)
    assert ask(part(2, 2, p[200:]), size, part(1, 2, p[:200])) == "Adobe RGB"
    assert ask(part(1, 2, p[:200]), size) == ask(part(1, 1, b"broken")) == "?" and ask(size) == ask() == "" and ask(seg(0xE2, b"MPF\0" + bytes(20)), size) == ""


def test_none_is_not_unknown():
    assert colours.of_icc(None) == ("", False) and colours.of_icc(b"") == ("", False)
    assert colours.of_icc(b"not a profile at all") == ("?", False)
    assert colours.of_icc(GREY)[1] is True


def png(tmp_path, *notes, kind=2):
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    row = b"\0" + bytes(4 * (3 if kind == 2 else 1))
    f = tmp_path / "a.png"
    f.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, kind, 0, 0, 0)) + b"".join(chunk(*n) for n in notes)
                  + chunk(b"IDAT", zlib.compress(row * 4)) + chunk(b"IEND", b""))
    i = library.Item("1", str(f), "", 1)
    i.read_facts()
    return i.ok, i.colour, i.grey, i.bits


CHRM = lambda *xy: (b"cHRM", struct.pack(">8I", *(round(v * 1e5) for v in xy)))
GAMA = lambda g: (b"gAMA", struct.pack(">I", round(g * 1e5)))


def test_the_notes_of_a_png(tmp_path):
    p3, srgb, adobe, wide = (b"iCCP", b"x\0\0" + zlib.compress(icc("Display P3"))), (b"sRGB", b"\0"), CHRM(*D65, *SPACES["Adobe RGB"][1]), CHRM(*D65, *SPACES["sRGB"][1])
    numbers = lambda *v: (b"cICP", bytes([*v, 0, 1]))
    for notes, said in (((), ""), ((srgb,), "sRGB"), ((p3,), "Display P3"), ((p3, srgb), "Display P3"), ((numbers(12, 13),), "Display P3"), ((numbers(12, 13), p3), "Display P3"),
                        ((numbers(1, 13), p3), "?"),                   # two words, and one of them is wrong
                        ((numbers(9, 16),), "Rec. 2020, PQ"), ((adobe, GAMA(.45471)), "Adobe RGB"), ((adobe, GAMA(1)), "Adobe RGB, linear"), ((wide, GAMA(.45455)), "sRGB"), ((wide,), "sRGB"),
                        ((GAMA(.45455),), ""), ((GAMA(1),), "sRGB, linear"), (((b"iCCP", b"x\0\0broken"),), "?")):
        assert png(tmp_path, *notes) == (True, said, False, 8), said
    assert png(tmp_path, kind=0) == (True, "", True, 8)


def test_by_what_the_file_is_and_not_by_its_ending(tmp_path):
    """A phone's WebP, a PNG and a JPEG under each other's names."""
    from PIL import Image
    a, p = Image.fromarray((picture() >> 8).astype(np.uint8)), icc("Adobe RGB")

    def said(name, form, **k):
        a.save(tmp_path / name, form, **k)
        i = library.Item("1", str(tmp_path / name), "", 1)
        i.read_facts()
        return i.colour, i.w
    for form in ("WEBP", "PNG", "JPEG"):
        for end in ("jpg", "png"):
            assert said(f"{form}1.{end}", form, icc_profile=p) == ("Adobe RGB", 128), (form, end)
            assert said(f"{form}2.{end}", form) == ("", 128), (form, end)
    assert said("a.jpg", "TIFF") == ("?", 128)                         # what it says then, nobody has looked into


# --- files, as the folder is read --------------------------------------------------------------------

def found(folder):
    c = library.Collection([str(folder)], lambda col: None)
    first = {}
    try:
        until(lambda: c.done)
        first = {i.name: (i.colour, i.grey) for i in c.items}
        until(lambda: not c.wording)
        return first, {i.name: (i.colour, i.grey) for i in c.items}
    finally:
        c.stop()


@needs
def test_a_jxl_of_jxl_photo_says_what_its_tiff_said(tmp_path):
    """At any distance: at some of them the header alone would call it sRGB."""
    want = {"prophoto": icc("ProPhoto"), "his": icc("ProPhoto", 2.2, own="LargeRGB-elle-V4-g22"), "wide": icc("ProPhoto", 2.2, own="Wide one"), "table": icc("sRGB", 1.7, own="A screen"), "adobe": icc("Adobe RGB"), "srgb": icc("sRGB"), "p3": icc("Display P3")}
    d = tmp_path / "in"
    d.mkdir()
    for n, p in want.items():
        tifffile.imwrite(d / f"{n}.tif", picture(), photometric="rgb", iccprofile=p, software="Capture One")
    tifffile.imwrite(d / "grey.tif", picture((96, 128)), photometric="minisblack", iccprofile=GREY, software="Capture One")
    tifffile.imwrite(d / "none.tif", picture(), photometric="rgb", software="Capture One")
    _, tiffs = found(d)
    assert tiffs["none.tif"] == ("", False) and tiffs["grey.tif"][1] and [tiffs[f"{n}.tif"][0] for n in want] == ["ProPhoto", "ProPhoto", "Wide one", "A screen", "Adobe RGB", "sRGB", "Display P3"]
    for dist in ("0", "0.1", "1"):
        out = tmp_path / dist
        r = subprocess.run(paths.script_command(engine.ENCODER) + [str(d), str(out), "--mode", "0", "--distance", dist, "--effort", "3"], capture_output=True, env=paths.child_env())
        assert r.returncode == 0
        first, jxls = found(out)
        assert {n: jxls[n + ".jxl"] for n in want} == {n: tiffs[n + ".tif"] for n in want} and jxls["grey.jxl"][1]
        assert all(c in (None, jxls[n][0]) for n, (c, _) in first.items())      # known at once, or not yet: never another name
        assert jxls["none.jxl"][0] == "sRGB"                           # (a JXL always says its colours)


@needs
def test_a_jxl_of_another_program(tmp_path):
    a = picture()
    d = tmp_path / "in"
    d.mkdir()
    for n, p in (("wide", icc("ProPhoto")), ("own", None), ("adobe", icc("Adobe RGB"))):
        (tmp_path / f"{n}.png").write_bytes(im.make_png(a, p))
    (tmp_path / "grey.png").write_bytes(im.make_png(a[..., 0], None))
    from PIL import Image
    Image.fromarray((a >> 8).astype(np.uint8)).save(tmp_path / "photo.jpg", icc_profile=icc("Adobe RGB"))
    for name, src, *opts in (("lossy", "wide.png", "-d", "1"), ("plain", "own.png", "-d", "1"), ("whole", "wide.png", "-d", "0"), ("whole2", "adobe.png", "-d", "0"),
                             ("grey", "grey.png", "-d", "0"), ("packed", "photo.jpg", "--lossless_jpeg=1"), ("packed 写真", "photo.jpg", "--lossless_jpeg=1", "-e", "3")):
        subprocess.run([paths.tool("cjxl"), str(tmp_path / src), str(d / f"{name}.jxl"), "--quiet", *opts], check=True, capture_output=True)
    first, last = found(d)
    want = {"lossy": "ProPhoto", "plain": "sRGB", "whole": "ProPhoto", "whole2": "Adobe RGB", "packed": "Adobe RGB", "packed 写真": "Adobe RGB"}
    assert {n: last[n + ".jxl"][0] for n in want} == want and last["grey.jxl"][1]
    assert all(c in (None, want.get(n[:-4], "?")) for n, (c, _) in first.items())      # "not yet" is no answer, and never "none"
    # Another program puts other colours into a master, or lays its notes into another picture: the header's word stands.
    (tmp_path / "t").mkdir()
    tifffile.imwrite(tmp_path / "t" / "m.tif", a, photometric="rgb", iccprofile=icc("ProPhoto"), software="Capture One")
    assert subprocess.run(paths.script_command(engine.ENCODER) + [str(tmp_path / "t"), str(tmp_path / "t"), "--mode", "0", "--distance", "1", "--effort", "1"], capture_output=True, env=paths.child_env()).returncode == 0
    subprocess.run([paths.tool("cjxl"), str(tmp_path / "own.png"), str(d / "turned.jxl"), "--quiet", "-d", "1", "--container=1"], check=True, capture_output=True)
    subprocess.run([paths.tool("exiftool"), "-q", "-overwrite_original", "-tagsfromfile", str(tmp_path / "t" / "m.jxl"), "-xmp:all", str(d / "turned.jxl")], check=True, capture_output=True)
    _, last = found(d)
    assert last["turned.jxl"] == ("sRGB", False)
    (d / "cut.jxl").write_bytes((d / "packed.jxl").read_bytes()[:900])
    _, last = found(d)
    assert last["cut.jxl"][0] == "?"


@needs
def test_a_packed_profile_is_unpacked_once(tmp_path):
    """The second file's picture is damaged: only what is known already can name it."""
    (tmp_path / "a.png").write_bytes(im.make_png(np.random.default_rng(1).integers(0, 65535, (200, 200, 3), np.uint16), CURVED))
    f, g = tmp_path / "a.jxl", tmp_path / "b.jxl"
    subprocess.run([paths.tool("cjxl"), str(tmp_path / "a.png"), str(f), "--quiet", "-d", "0", "-e", "1", "--container=1"], check=True, capture_output=True)
    b = bytearray(f.read_bytes())
    b[-20000:] = bytes(20000)
    g.write_bytes(b)
    was = [[p.stat().st_size, p.stat().st_mtime_ns] for p in (f, g)]
    asker = engine.Probe("words")
    try:
        ask = lambda files, was: asker.ask(op="colours", files=[str(p) for p in files], was=was, within=60)["colours"]
        assert asker.ask(op="colours", files=[], was=[], within=1)["colours"] == []
        name = ask([f], was[:1])[0][0]
        assert name not in ("", "?", None)
        assert ask([f, g], was) == [[name, False]] * 2
        assert ask([f], [[1, 2]]) == [["?", False]]                    # another file by now
    finally:
        asker.close()


class Io(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in ("reads", "writes", "others", "read", "written", "other")]


@needs
def test_a_scanner_s_long_profile_does_not_cost_the_whole_scan(tmp_path):
    """200 KB of profile before a picture of 20 MB: named, with or without jxl-photo's notes, and only the beginning is read."""
    rng = np.random.default_rng(3)
    letters = "".join(map(chr, rng.integers(97, 123, 200_000)))
    p = by_hand("Scanner of mine " + letters, [(.4754, .2446, .0184), (.3397, .6720, .1133), (.1491, .0834, .6932)], GAMMA(1.8))
    a = rng.integers(0, 65535, (2000, 1800, 3), np.uint16)
    (tmp_path / "in").mkdir()
    tifffile.imwrite(tmp_path / "in" / "a.tif", a, photometric="rgb", iccprofile=p, software="SilverFast 9")
    assert subprocess.run(paths.script_command(engine.ENCODER) + [str(tmp_path / "in"), str(tmp_path / "out"), "--mode", "0", "--distance", "0", "--effort", "1"], capture_output=True, env=paths.child_env()).returncode == 0
    (tmp_path / "b.png").write_bytes(im.make_png(a, p))
    subprocess.run([paths.tool("cjxl"), str(tmp_path / "b.png"), str(tmp_path / "out" / "b.jxl"), "--quiet", "-d", "0", "-e", "1"], check=True, capture_output=True)
    k, n = ctypes.WinDLL("kernel32"), Io()
    k.OpenProcess.restype, k.GetProcessIoCounters.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p]
    asker = engine.Probe("words")
    try:
        for name in ("a.jxl", "b.jxl"):
            f = tmp_path / "out" / name
            ask = lambda: asker.ask(op="colours", files=[str(f)], was=[[f.stat().st_size, f.stat().st_mtime_ns]], within=60)["colours"][0][0]
            assert f.stat().st_size > 15 << 20
            said = ask()                                               # (the scripts are loaded with the first question)
            h = k.OpenProcess(0x1000, False, asker.child.p.pid)
            k.GetProcessIoCounters(ctypes.c_void_p(h), ctypes.byref(n))
            was = n.read
            assert said == ask() == "Scanner of mine " + letters[:23] + "…"
            k.GetProcessIoCounters(ctypes.c_void_p(h), ctypes.byref(n))
            k.CloseHandle(ctypes.c_void_p(h))
            assert n.read - was < 4 << 20
    finally:
        asker.close()


CURVED = icc("ProPhoto", 2.05)                                       # (a curve libjxl keeps as a profile)


# --- the lines -------------------------------------------------------------------------------------------

class I:
    def __init__(self, colour, grey=False):
        self.colour, self.grey = colour, grey


SOME = [("ProPhoto", False)] * 31 + [("sRGB", False)] * 16 + [("", False)] * 2
STATES = [                                                             # (photos, what Photos says, masters, copies), in both languages
    (SOME, ("Colours: 31 ProPhoto, 16 sRGB, 2 without a profile", "Colours: they stay as they are (31 ProPhoto, 16 sRGB, 2 without a profile)",
            "Colours: to sRGB (from 31 ProPhoto, 16 sRGB). 2 have no profile and are taken as sRGB"),
     ("Cores: 31 ProPhoto, 16 sRGB, 2 sem perfil", "Cores: ficam como estão (31 ProPhoto, 16 sRGB, 2 sem perfil)",
      "Cores: para sRGB (de 31 ProPhoto, 16 sRGB). 2 não têm perfil e são tratadas como sRGB")),
    ([("ProPhoto", False)] * 3, ("Colours: ProPhoto", "Colours: they stay as they are (ProPhoto)", "Colours: from ProPhoto to sRGB"),
     ("Cores: ProPhoto", "Cores: ficam como estão (ProPhoto)", "Cores: de ProPhoto para sRGB")),
    ([("sRGB", False)] * 3, ("Colours: sRGB", "Colours: they stay as they are (sRGB)", "Colours: in sRGB already"), ("Cores: sRGB", "Cores: ficam como estão (sRGB)", "Cores: já em sRGB")),
    ([("", False)] * 3, ("Colours: no profile", "Colours: they stay as they are (no profile)", "Colours: no profile, so they are taken as sRGB"),
     ("Cores: sem perfil", "Cores: ficam como estão (sem perfil)", "Cores: sem perfil, tratadas como sRGB")),
    ([("?", False)] * 2, ("Colours: unknown profile", "Colours: they stay as they are (unknown profile)", "Colours: to sRGB (from unknown profile)"),
     ("Cores: perfil desconhecido", "Cores: ficam como estão (perfil desconhecido)", "Cores: para sRGB (de perfil desconhecido)")),
    ([("Dot Gain 20%", True), ("", True)], ("Colours: grey", "Colours: they stay as they are (grey)", "Colours: grey stays grey"),
     ("Cores: tons de cinza", "Cores: ficam como estão (tons de cinza)", "Cores: tons de cinza continuam em cinza")),
    ([("ProPhoto", False), ("x", True)], ("Colours: 1 ProPhoto, 1 in grey", "Colours: they stay as they are (1 ProPhoto, 1 in grey)", "Colours: from ProPhoto to sRGB. 1 in grey stays grey"),
     ("Cores: 1 ProPhoto, 1 em tons de cinza", "Cores: ficam como estão (1 ProPhoto, 1 em tons de cinza)", "Cores: de ProPhoto para sRGB. 1 em tons de cinza continua em cinza")),
    ([(None, False)] * 2 + [("sRGB", False)], ("Colours: 1 sRGB, 2 still being read", "Colours: they stay as they are (1 sRGB, 2 still being read)", "Colours: to sRGB (from 1 sRGB, 2 still being read)"),
     ("Cores: 1 sRGB, 2 ainda sendo lidas", "Cores: ficam como estão (1 sRGB, 2 ainda sendo lidas)", "Cores: para sRGB (de 1 sRGB, 2 ainda sendo lidas)")),
    ([(n, False) for n in ("a", "a", "b", "b", "c", "c", "d", "e")], ("Colours: 2 a, 2 b, 2 c, 2 in others", "Colours: they stay as they are (2 a, 2 b, 2 c, 2 in others)", "Colours: to sRGB (from 2 a, 2 b, 2 c, 2 in others)"),
     ("Cores: 2 a, 2 b, 2 c, 2 em outros", "Cores: ficam como estão (2 a, 2 b, 2 c, 2 em outros)", "Cores: para sRGB (de 2 a, 2 b, 2 c, 2 em outros)"))]


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    d = tmp_path_factory.mktemp("page")
    (d / "in").mkdir()
    from PIL import Image
    Image.fromarray((picture() >> 8).astype(np.uint8)).save(d / "in" / "a.jpg", icc_profile=icc("Adobe RGB"))
    Image.fromarray((picture() >> 8).astype(np.uint8)).save(d / "in" / "b.jpg")
    with drive.Session([d / "in"], data=d / "data", size=(1200, 860)) as s:
        s.wait("App.photos?.done")
        s.js("language('en')")
        yield s
        assert not [x for x in s.log if "409" not in x], s.log


@browser
def test_the_lines_of_every_state(page):
    for rows, *said in STATES:
        c = colours.count(I(*r) for r in rows)
        items = json.dumps([{"colour": a, "grey": g} for a, g in rows])
        for lang, (photos, masters, copies) in zip(("en", "pt"), said):
            page.js(f"App.lang = '{lang}'")
            assert page.js(f"t('col.line', {{ a: coloursSay(coloursOf({items})) }})") == photos
            for task, want in (("masters", masters), ("pack", masters), ("tiff", masters), ("jpeg", masters), ("srgb", copies), ("phone", copies)):
                assert page.js(f"Convert.colours({{ task: '{task}', todo: 1, opts: {{}}, colours: {json.dumps(c)} }}).textContent") == want
        assert page.js(f"coloursOf({items})") == json.loads(json.dumps(c))              # both sides count alike
    page.js("language('en')")
    assert page.js("Convert.colours({ task: 'masters', todo: 0, colours: {} })") is None


@browser
def test_where_it_stands(page):
    page.js("go('photos')")
    page.wait("Grid.cells.size === 2")
    assert page.js("$('#found-colours').textContent") == "Colours: 1 Adobe RGB, 1 without a profile"
    assert page.js("$$('#grid .cell[data-id]').map(c => [$('.pic', c).title, $('.named', c).title, c.getAttribute('aria-label').split(', ').pop()])") == \
        [["a.jpg\nColours: Adobe RGB"] * 2 + ["Colours: Adobe RGB"], ["b.jpg\nColours: no profile"] * 2 + ["Colours: no profile"]]
    page.js("go('convert')")
    page.wait("$('#cv-panel .colours')")
    assert page.js("$('#cv-panel .colours').textContent") == "Colours: they stay as they are (1 Adobe RGB, 1 without a profile)"
    page.js("$('[data-task=srgb]').click()")
    page.wait("$('#cv-panel .colours')?.textContent.includes('to sRGB')")
    assert page.js("$('#cv-panel .colours').textContent") == "Colours: from Adobe RGB to sRGB. 1 has no profile and is taken as sRGB"
    page.js("go('photos')")


@browser
def test_a_name_that_comes_later_is_shown(page):
    page.js("go('photos'); window.kept = App.photos.items.map(i => i.colour); App.photos.items[1].colour = null; Photos.render()")
    assert page.js("$('#found-colours').textContent") == "Colours: 1 Adobe RGB, 1 still being read"
    page.js("{ const i = App.photos.items[1]; emit('words', { id: App.photos.id, words: { [i.id]: ['', 0, null, 'ProPhoto', false] } }); }")
    page.wait("$('#found-colours').textContent === 'Colours: 1 Adobe RGB, 1 ProPhoto'", 5)
    assert page.js("$('#grid .cell:nth-child(2) .pic, .cell[data-id$=\"-1\"] .pic').title") == "b.jpg\nColours: ProPhoto"
    page.js("App.photos.items.forEach((i, n) => i.colour = kept[n]); Photos.render()")


@browser
def test_compare_calls_them_the_same(page):
    """One name everywhere; the profile's own one where the pointer rests."""
    page.js("Compare.open(App.photos.items[0].id)")
    page.wait("Compare.photo && $('#compare .facts')?.textContent.includes('Adobe RGB')", 60)
    own = "by hand Adobe RGB"
    assert page.js("[...$$('#compare .facts')].find(f => f.textContent.includes('Adobe RGB')).title") == own
    assert own not in page.js("$('#compare').innerText")
    page.js("Compare.photo.profile = '?'; Compare.photo.own_profile = ''; Compare.paint()")
    assert "unknown profile" in page.js("$('#compare').innerText")
    page.js("Compare.open(App.photos.items[1].id)")
    page.wait("Compare.photo?.id === App.photos.items[1].id && $('#compare .facts')", 60)
    assert "no profile" in page.js("$('#compare').innerText").lower()
    page.js("go('photos')")
