#!/usr/bin/env python3
"""Round 131, commit 3: the wizard's distance menu knows the libjxl that makes
the masters, and the recompressor never lays a photo on its side with a libjxl
before 0.12 (plan, section 7)."""

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_programs_r131_run import (  # noqa: E402,F401
    HERE, NEW_VERSION, OLD, WHICH, World, needs_old, wp)

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")
pytestmark = [
    pytest.mark.skipif(os.name != "nt", reason="the real libjxl versions of a Windows PC"),
    pytest.mark.skipif(not all(WHICH.values()), reason="needs libjxl, ExifTool and ImageMagick"),
]
c = wp._common
POLICIES = ["--on-unknown", "convert", "--on-regeneration", "convert", "--on-downgrade",
            "convert", "--jbrd-policy", "convert", "--no-keep-smaller", "--distance", "1"]


def corner(jxl, tmp):
    """(width, height, the corner with the red mark) as a viewer shows it."""
    png = tmp / "look.png"
    subprocess.run([str(HERE / "djxl.exe"), str(jxl), str(png)], check=True, capture_output=True,
                   stdin=subprocess.DEVNULL)
    a = np.asarray(Image.open(png).convert("RGB")).astype(int)
    h, w = a.shape[:2]
    parts = {"top left": a[:h // 4, :w // 4], "top right": a[:h // 4, -w // 4:],
             "bottom left": a[-h // 4:, :w // 4], "bottom right": a[-h // 4:, -w // 4:]}
    red = max(parts, key=lambda k: (parts[k][..., 0] - parts[k][..., 1] - parts[k][..., 2]).mean())
    return w, h, red


@pytest.fixture(scope="module")
def turned(tmp_path_factory):
    """One JXL per orientation 1 to 8 (from a JPEG, by the installed libjxl),
    and what each shows."""
    w = World(tmp_path_factory.mktemp("turned") / "向き [1] 5%")
    jpg, jxl = w.root / "jpg", w.root / "jxl"
    jpg.mkdir()
    for o in range(1, 9):
        a = np.full((120, 180, 3), 90, np.uint8)
        a[:36, :54] = (230, 20, 20)
        im = Image.fromarray(a)
        ex = im.getexif()
        ex[274] = o
        im.save(jpg / f"o{o} [x].jpg", quality=95, exif=ex)
    r = w.run("jxl_jpeg_transcoder.py", jpg, jxl, "--mode", "2", env={"JXLPHOTO_PROGRAMS": ""})
    assert r.returncode == 0, r.said
    want = {p.name: corner(p, w.root) for p in w.made(jxl)}
    assert len(want) == 8 and len(set(want.values())) == 8, want
    return w, jxl, want


def _path(version):
    return str(HERE if version == NEW_VERSION else HERE.parent / version) + os.pathsep \
        + os.environ["PATH"]


@needs_old
@pytest.mark.parametrize("version", [NEW_VERSION, "0.11.2"])
def test_no_copy_lies_on_its_side(turned, version, tmp_path):
    w, jxl, want = turned
    out = tmp_path / "copies [1]"
    r = w.run("jxl_recompressor.py", jxl, out, "--mode", "2", *POLICIES,
              env={"JXLPHOTO_PROGRAMS": "", "PATH": _path(version)})
    got = {p.name: corner(p, tmp_path) for p in w.made(out)}
    if version == NEW_VERSION:
        assert r.returncode == 0 and got == want, r.said
        return
    assert r.returncode == 1 and got == {n: v for n, v in want.items() if n.startswith("o1")}
    for o in range(2, 9):
        assert f"libjxl 0.11.2 would turn this photo (orientation {o} in its picture data)" \
            in r.said, r.said
    assert "jxl_photo.py setup" in r.said


@needs_old
def test_a_resized_copy_is_right_with_the_old_one_too(turned, tmp_path):
    """That route decodes with djxl first, which turns the pixels: not refused."""
    w, jxl, want = turned
    out = tmp_path / "small [1]"
    r = w.run("jxl_recompressor.py", jxl, out, "--mode", "2", *POLICIES, "--resize-long", "90",
              env={"JXLPHOTO_PROGRAMS": "", "PATH": _path("0.11.2")})
    assert r.returncode == 0, r.said
    assert {p.name: corner(p, tmp_path)[2] for p in w.made(out)} == {
        n: v[2] for n, v in want.items()}


@needs_old
def test_in_place_the_photo_stays(turned, tmp_path):
    w, jxl, _want = turned
    d = tmp_path / "in place [1]"
    shutil.copytree(jxl, d)

    def sums():
        return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in d.glob("*.jxl")}
    before = sums()
    r = w.run("jxl_recompressor.py", d, "--mode", "8", *POLICIES, "--delete-confirm-off",
              env={"JXLPHOTO_PROGRAMS": "", "PATH": _path("0.11.2")})
    after = sums()
    assert r.returncode == 1 and set(after) == set(before), r.said
    assert [n for n in before if after[n] != before[n]] == ["o1 [x].jxl"]


def test_a_version_that_is_not_known_or_new_is_not_refused(monkeypatch, tmp_path):
    import jxl_recompressor as rec
    asked = []
    monkeypatch.setattr(rec, "_header_fields", lambda p: {"icc": False, "xyb": True})
    monkeypatch.setattr(rec, "_jxl_orientation", lambda p: asked.append(p) or 6)
    for v in (None, (0, 12, 0), (0, 13, 0), (1, 0, 0)):
        monkeypatch.setattr(rec, "_tool_version", lambda exe, v=v: v)
        rec._refuse_an_old_libjxl(tmp_path / "x.jxl")
    assert not asked
    monkeypatch.setattr(rec, "_tool_version", lambda exe: (0, 11, 2))
    with pytest.raises(RuntimeError, match="orientation 6"):
        rec._refuse_an_old_libjxl(tmp_path / "x.jxl")
    monkeypatch.setattr(rec, "_jxl_orientation", lambda p: None)
    with pytest.raises(RuntimeError, match="cannot be read"):
        rec._refuse_an_old_libjxl(tmp_path / "x.jxl")


# --- The distance menu ---------------------------------------------------------------

def _menu(monkeypatch, tmp_path, answer):
    monkeypatch.setattr(wp.ConfigManager, "_get_config_path", lambda self: tmp_path / "c.json")
    cfg = wp.ConfigManager()
    menu = wp.InteractiveMenu(cfg, wp.DependencyChecker(cfg))
    seen = {}

    class UI(wp.ScriptedUI):
        def choose(self, qid, prompt, options, default=None, **k):
            seen[qid] = (options, default)
            return super().choose(qid, prompt, options, default, **k)
    ui = UI({"job.quality": answer})
    monkeypatch.setattr(wp.InteractiveMenu, "ui", property(lambda self: ui))
    work = {"_task": "archive_tiff", "origin_format": "tiff", "dest_format": "jxl"}
    menu._job_quality(work)
    return seen["job.quality"], work


def test_the_menu_of_everybody_else_is_unchanged(monkeypatch, tmp_path):
    if (0, 12) > c._tool_version("cjxl")[:2]:
        pytest.skip("the installed libjxl is 0.11")
    (options, default), work = _menu(monkeypatch, tmp_path, "2")
    assert [o[1] for o in options] == [
        "d=0    — lossless", "d=0.05 — finest lossy available",
        "d=0.1  — near-lossless (recommended)", "d=0.5  — high-quality lossy (headroom for "
        "later edits)", "d=0.7  — visually lossless (keeps the grain texture)",
        "d=1    — visually lossless (JPEG XL's definition)",
        "your distance (0-25) — shows every distance's size"]
    assert work["distance"] == 0.05 and default == "3"


@needs_old
def test_the_menu_with_0_11_2_chosen_for_masters(monkeypatch, tmp_path):
    monkeypatch.setitem(c._CHOICE, "masters", str(OLD / "cjxl.exe"))
    try:
        (options, default), work = _menu(monkeypatch, tmp_path, "2")
    finally:
        c._tool_version.cache_clear()
    assert options[1] == ("2", "d=0.01 — finest lossy with libjxl 0.11.2 (about 1.75 times the "
                               "size of d=0.05)", "", "", "")
    assert options[2][1] == "d=0.05 — fine lossy" and options[2][2].strip()
    assert work["distance"] == 0.01 and default == "4"      # still d=0.1
    assert len(options) == 8


def test_a_floor_that_is_not_known_adds_nothing(monkeypatch):
    monkeypatch.setattr(wp, "_child_floor_known", lambda: False)
    monkeypatch.setattr(wp, "_child_distance_floor", lambda: 0.01)
    assert wp._distance_choices() is wp._DISTANCE_CHOICES


# --- A lossy JXL that holds a scanner's or table profile whole (#1144) ----------------------

@pytest.fixture(scope="module")
def whole_profile(tmp_path_factory):
    """Two folders: a lossy JXL whose codestream holds its table-curve profile
    whole; and what must go on as before: a lossy one whose profile the codec
    knows, and a lossless one with the table profile."""
    from _icc_fixtures import romm_toe_icc
    import jxl_recompressor as rec
    import tifffile
    w = World(tmp_path_factory.mktemp("profile") / "色 [1] 5%")
    y, x = np.mgrid[0:160, 0:240]
    a = np.stack([x * 200 + y * 30, y * 300, x * 90 + y * 120], 2).astype(np.uint16)
    known = rec._build_matrix_trc_icc("Adobe-like", [(0.64, 0.33), (0.21, 0.71), (0.15, 0.06)],
                                      (0.3457, 0.3585), 2.2)
    out = {}
    for name, icc, d in (("whole", romm_toe_icc(), "1"), ("known", known, "1"),
                         ("lossless", romm_toe_icc(), "0")):
        tif, jxl = w.root / f"tif {name}", w.root / name
        tif.mkdir()
        tifffile.imwrite(tif / "a [x].tif", a, photometric="rgb", metadata=None,
                         extratags=[(34675, 7, len(icc), icc, True)])
        r = w.run("jxl_tiff_encoder.py", tif, jxl, "--mode", "2", "--distance", d,
                  "--scan-distance", d, "--icc-png-strategy", "always", "--no-preflight",
                  env={"JXLPHOTO_PROGRAMS": ""})
        assert r.returncode == 0, r.said
        h = c._header_fields(w.made(jxl)[0])
        out[name] = jxl, (h["icc"], h["xyb"])
    assert out["whole"][1] == (True, True) and out["lossless"][1] == (True, False)
    assert out["known"][1] == (False, True)
    return w, {k: v[0] for k, v in out.items()}


REFUSED = "libjxl 0.11.2 would lose this photo's colours"


@needs_old
@pytest.mark.parametrize("distance", ["2", "0"])
@pytest.mark.parametrize("mode", ["2", "8"])
def test_a_profile_held_whole_is_not_encoded_again_with_the_old_one(whole_profile, tmp_path, mode,
                                                                    distance):
    """The new file's record named a profile its pixels were not in: 15 dB."""
    w, jxl = whole_profile
    d, out = tmp_path / "own [1]", tmp_path / "copies [1]"
    shutil.copytree(jxl["whole"], d)
    before = {p.name: p.read_bytes() for p in d.iterdir()}
    r = w.run("jxl_recompressor.py", d, *([out] if mode == "2" else ["--delete-confirm-off"]),
              "--mode", mode, *POLICIES[:-1], distance,
              env={"JXLPHOTO_PROGRAMS": "", "PATH": _path("0.11.2")})
    assert r.returncode == 1 and REFUSED in r.said and "0.12 or newer" in r.said, r.said
    assert "jxl_photo.py setup" in r.said and not w.made(out)
    assert {n: (d / n).read_bytes() for n in before} == before and len(w.made(d)) == 1


@needs_old
@pytest.mark.parametrize("name", ["known", "lossless"])
def test_the_other_profiles_go_on_with_the_old_one(whole_profile, tmp_path, name):
    w, jxl = whole_profile
    r = w.run("jxl_recompressor.py", jxl[name], tmp_path / "o", "--mode", "2", *POLICIES[:-1], "2",
              env={"JXLPHOTO_PROGRAMS": "", "PATH": _path("0.11.2")})
    assert r.returncode == 0 and w.made(tmp_path / "o") and REFUSED not in r.said, r.said


def test_the_installed_libjxl_keeps_such_a_file_as_it_is(whole_profile, tmp_path):
    w, jxl = whole_profile
    r = w.run("jxl_recompressor.py", jxl["whole"], tmp_path / "o", "--mode", "2", *POLICIES[:-1],
              "2", env={"JXLPHOTO_PROGRAMS": "", "PATH": _path(NEW_VERSION)})
    assert r.returncode == 0 and REFUSED not in r.said, r.said
    assert w.made(tmp_path / "o")[0].read_bytes() == w.made(jxl["whole"])[0].read_bytes()


def test_a_header_that_cannot_be_read_is_refused_with_an_old_one(monkeypatch, tmp_path):
    import jxl_recompressor as rec
    monkeypatch.setattr(rec, "_tool_version", lambda exe: (0, 11, 2))
    monkeypatch.setattr(rec, "_jxl_orientation", lambda p: 1)
    for h, refused in ((None, True), ({"icc": None, "xyb": True}, True),
                       ({"icc": True, "xyb": None}, True), ({"icc": True, "xyb": True}, True),
                       ({"icc": False, "xyb": True}, False), ({"icc": True, "xyb": False}, False)):
        monkeypatch.setattr(rec, "_header_fields", lambda p, h=h: h)
        if refused:
            with pytest.raises(RuntimeError, match="would lose this photo's colours"):
                rec._refuse_an_old_libjxl(tmp_path / "x.jxl")
        else:
            rec._refuse_an_old_libjxl(tmp_path / "x.jxl")


@pytest.mark.parametrize("line,kind", [
    ('Color space: 217872-byte ICC profile, CMM type: "", color space: "RGB "', "icc"),     # 0.11
    ('217872-byte ICC profile, CMM type: "", Color space: "RGB "', "icc"),                  # 0.12 on
    ("Color space: RGB, D65, sRGB primaries, sRGB transfer function", "enum"), ("", None)])
def test_the_words_of_every_jxlinfo(monkeypatch, tmp_path, line, kind):
    import jxl_recompressor as rec
    text = f"JPEG XL image, 800x600, (possibly) lossless, 16-bit RGB\nOrientation: 1\n{line}\n"
    monkeypatch.setattr(rec, "_jxlinfo_text", lambda p: text)
    assert rec._jxlinfo_colour(tmp_path / "x.jxl") == (kind, False)


@needs_old
def test_a_lossless_master_with_a_table_profile_keeps_its_colours(tmp_path):
    """Read as a colour space the codec knows, it went straight through cjxl
    0.11: 25 dB with this profile, 20 with a scanner's, exit 0."""
    import tifffile
    icc = Path(WHICH["magick"]).resolve().parent / "sRGB.icc"
    if not icc.is_file() or icc.stat().st_size < 20000:
        pytest.skip("LOUD: no sRGB.icc with tables beside magick: this case is NOT tested here")
    w = World(tmp_path / "色 [1] 5%")
    y, x = np.mgrid[0:300, 0:400]
    a = np.stack([x * 120 + y * 16, y * 170, x * 50 + y * 70], 2).astype(np.uint16)
    for p in w.src.iterdir():
        p.unlink()
    data = icc.read_bytes()
    tifffile.imwrite(w.src / "a.tif", a, photometric="rgb", metadata=None,
                     extratags=[(34675, 7, len(data), data, True)])
    env = {"JXLPHOTO_PROGRAMS": "", "PATH": _path(NEW_VERSION)}
    r = w.encode("--overwrite", "--distance", "0", "--scan-distance", "0", env=env)
    assert r.returncode == 0, r.said
    r = w.run("jxl_recompressor.py", w.out, w.root / "copy", "--mode", "2", *POLICIES,
              env=dict(env, PATH=_path("0.11.2")))
    assert r.returncode == 0, r.said
    r = w.run("jxl_tiff_decoder.py", w.root / "copy", w.root / "back", "--mode", "2", env=env)
    assert r.returncode == 0, r.said
    back = tifffile.imread(w.root / "back" / "a.tif").astype(float)
    assert 20 * np.log10(65535 / np.sqrt(((back - a) ** 2).mean())) > 40
