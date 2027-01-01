"""The page docs/without_jxl_photo.md keeps its word: tools/get_tiffs_back.py, which
uses nothing of JXL Photo, gives from the encoder's masters the TIFFs the decoder gives.

A change of the notes in dc:Relation (a new form, another name, another place) fails
here. Then the masters made so far still have the old notes: the script learns the new
form BESIDE the old one, and the page says it. Real codecs and ExifTool.
"""
import ast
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
import tifffile
from _icc_fixtures import grey_toe_icc, romm_toe_icc

import jxl_recompressor as rec

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "tools" / "get_tiffs_back.py"
PAGE = REPO / "docs" / "without_jxl_photo.md"
HOSTILE = "吾妻山 [tmp] 50%off"
needs_tools = pytest.mark.skipif(not all(shutil.which(t) for t in ("cjxl", "djxl", "exiftool", "magick")),
                                 reason="needs cjxl, djxl, exiftool and magick on PATH")
LARGE = bytes(range(250)) * 20                          # over 4 KB: in the tag box, not in a note
LAYOUT = {256, 257, 258, 259, 262, 273, 277, 278, 279, 284, 317, 339}


def _photo():
    """160 x 120 with colours outside sRGB, smooth: a lossy encode keeps it close."""
    y, x = np.mgrid[0:120, 0:160] / 160
    a = np.dstack([x, 0.5 + 0.4 * np.sin(7 * y), 0.3 + 0.3 * np.cos(9 * x * y)])
    return np.round(a * 60000 + 2000).astype("u2")


def _write(path, *pages):
    with tifffile.TiffWriter(path) as t:
        for a, more in pages:
            t.write(a, metadata=None, software="",
                    photometric="rgb" if a.ndim == 3 and a.shape[2] > 2 else "minisblack", **more)


def _sources(folder):
    folder.mkdir(parents=True)
    photo = _photo()
    grey, infrared = photo[..., 1], np.rot90(photo[..., 0], 2).copy()
    prophoto = rec._build_matrix_trc_icc("ProPhoto (test)", [(0.7347, 0.2653), (0.1596, 0.8404), (0.0366, 0.0001)],
                                         (0.3457, 0.3585), 1.8)
    adobe = rec._adobe_rgb_icc_bytes()
    _write(folder / "prophoto.tif", (photo, {"iccprofile": prophoto}))
    _write(folder / "adobe 8 bits.tif", ((photo // 257).astype("u1"), {"iccprofile": adobe}))
    _write(folder / "table curve.tif", (photo, {"iccprofile": romm_toe_icc()}))
    _write(folder / "table curve and alpha.tif", (np.dstack([photo, infrared]), {"iccprofile": romm_toe_icc(), "extrasamples": [2]}))
    _write(folder / "no profile.tif", (photo, {}))
    _write(folder / "grey.tif", (grey, {}))
    _write(folder / "grey table curve.tif", (grey, {"iccprofile": grey_toe_icc()}))
    _write(folder / "infrared inside.tif", (np.dstack([photo, infrared]), {"iccprofile": prophoto, "extrasamples": [0]}))
    _write(folder / "second page without profile.tif", (photo, {"iccprofile": prophoto}), (photo[::-1].copy(), {}))
    _write(folder / "scan_page2.tif",
           (photo, {"iccprofile": adobe, "resolution": (2400, 2400), "resolutionunit": 2, "extratags": [
               (271, 2, 0, "Epson", True), (35243, 7, 5, b"abcde", True), (35244, 7, len(LARGE), LARGE, True),
               (65001, 3, 3, (1, 2, 60000), True), (65002, 5, 2, (1, 3, 2, 7), True)]}),
           (photo[::4, ::4], {"iccprofile": adobe, "subfiletype": 1}),
           (infrared, {"resolution": (1200, 1200), "resolutionunit": 2, "extratags": [
               (254, 4, 1, 4, True), (271, 2, 0, "Epson infrared", True)]}))
    for name in ("prophoto.tif", "scan_page2.tif"):
        shutil.move(folder / name, folder / "x.tif")    # a plain name for the command line
        subprocess.run(["exiftool", "-q", "-overwrite_original", "-api", "NoMandatory=1", "-Model=Z 7", "-DateTimeOriginal=2026:03:04 05:06:07",
                        "-ExposureTime=1/3000", "-GPSLatitude=35.5", "-GPSLatitudeRef=N", "-Orientation#=6",
                        "-XMP-dc:Subject=mine", "-XMP-dc:Relation=https://my.own", "-XMP-dc:Description=caption",
                        "-IPTC:Keywords=mine", "-XMP-xmp:CreatorTool=Capture One", "x.tif"], cwd=folder, check=True)
        shutil.move(folder / "x.tif", folder / name)


def _run(script, *args, code=0, **more):
    r = subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600, check=False,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8", **more})
    assert r.returncode == code, r.stdout[-3000:] + r.stderr[-3000:]
    return r.stdout + r.stderr


def _pages(path):
    """(picture, tags) of each page; the directories of the camera data are ExifTool's to read."""
    with tifffile.TiffFile(path) as t:
        return [(p.asarray(), {x.code: x.value for x in p.tags if x.code not in LAYOUT | {700, 34665, 34853}}) for p in t.pages]


def _said(path):
    """What ExifTool reads, by group, without what one decode writes about itself."""
    with open(path, "rb") as f:
        out = subprocess.run(["exiftool", "-j", "-n", "-G1", "-ExifIFD:all", "-GPS:all", "-XMP:all", "-"],
                             stdin=f, capture_output=True, check=True).stdout
    said = {k: v for k, v in json.loads(out)[0].items() if "XMP-xmpMM:History" not in k and k not in ("SourceFile", "XMP-x:XMPToolkit")}
    lines = said.pop("XMP-dc:Relation", [])
    said["own"] = [x for x in ([lines] if isinstance(lines, str) else lines)
                   if not re.match("jxlphoto-(src|srcsum|pixsum):", x)]
    return said


@pytest.fixture(scope="module")
def sources(tmp_path_factory):
    folder = tmp_path_factory.mktemp("alone") / HOSTILE / "in"
    _sources(folder)
    return folder


@pytest.fixture(scope="module")
def lossless(sources):
    return _encode(sources, "lossless", "--distance", "0")


def _encode(sources, name, *args):
    masters = sources.parent / name
    _run(REPO / "jxl_tiff_encoder.py", sources, masters, "--mode", "2", "--effort", "1", "--workers", "2",
         "--thumbnail-mode", "include", *args)
    return masters


def _compare(sources, masters):
    ours, alone = masters.parent / f"{masters.name} decoder", masters.parent / f"{masters.name} alone"
    _run(REPO / "jxl_tiff_decoder.py", masters, ours, "--mode", "2", "--no-preview", "--workers", "2")
    _run(SCRIPT, masters, alone)
    names = sorted(p.name for p in sources.glob("*.tif"))
    assert sorted(p.name for p in alone.rglob("*") if p.is_file()) == names == sorted(p.name for p in ours.glob("*.tif"))
    for name in names:
        a, b, first = _pages(ours / name), _pages(alone / name), _pages(sources / name)
        assert len(a) == len(b) == len(first), name
        for i, ((pa, ta), (pb, tb), (po, to)) in enumerate(zip(a, b, first, strict=True)):
            assert pa.dtype == pb.dtype == po.dtype and np.array_equal(pa, pb), (name, i)
            assert ta == tb, (name, i, {k for k in ta.keys() | tb.keys() if ta.get(k) != tb.get(k)})
            assert tb.get(34675) == to.get(34675), (name, i, "profile")
            if "lossless" in masters.name:
                assert np.array_equal(pb, po), (name, i)
            else:
                assert np.mean((pb.astype(float) - po) ** 2) ** .5 < np.iinfo(po.dtype).max / 100, (name, i, "40 dB")
        assert _said(ours / name) == _said(alone / name), name


@needs_tools
def test_a_lossless_master_gives_the_same_tiff_as_the_decoder(sources, lossless):
    _compare(sources, lossless)
    scan = _pages(lossless.parent / "lossless alone" / "scan_page2.tif")        # and once by name, not only "as the decoder"
    assert [t.get(254, 0) for _, t in scan] == [0, 1, 4]
    assert scan[0][1][35244] == LARGE and scan[0][1][65001] == (1, 2, 60000)
    assert scan[2][1][271] == "Epson infrared" and scan[2][1][282] == (1200, 1)
    said = _said(lossless.parent / "lossless alone" / "prophoto.tif")
    assert said["own"] == ["https://my.own", "jxlphoto-origin:tiff16"] and said["XMP-dc:Subject"] == "mine"
    assert said["ExifIFD:DateTimeOriginal"] == "2026:03:04 05:06:07" and said["GPS:GPSLatitude"] == 35.5


@needs_tools
@pytest.mark.parametrize("profiles", ["cautious", "always"])
def test_a_lossy_master_gives_the_same_tiff_as_the_decoder(sources, profiles):
    """always: the profile with a table curve is IN the file, and djxl gives linear
    sRGB. cautious: the file says sRGB, and only the note names the right profile."""
    _compare(sources, _encode(sources, f"lossy {profiles}", "--distance", "0.1", "--scan-distance", "same",
                              "--eight-bit-distance", "same", "--icc-png-strategy", profiles))


@needs_tools
def test_put_in_the_place_of_the_original_its_master_stays(sources, tmp_path):
    """The TIFF is newer than its master, and a sync made the master again from its own picture. An
    edited one is still a new version of the photo."""
    masters = _encode(sources, "for the sync", "--distance", "0.1")
    tiffs = tmp_path / "back"
    _run(SCRIPT, masters, tiffs)
    now = time.time() + 60
    for f in tiffs.glob("*.tif"):
        os.utime(f, (now, now))
    was = {f.name: f.read_bytes() for f in masters.glob("*.jxl")}
    sync = [REPO / "jxl_tiff_encoder.py", tiffs, masters, "--mode", "2", "--effort", "1", "--distance", "0.1", "--sync",
            "--thumbnail-mode", "include", "--no-overwrite-guard"]
    said = _run(*sync)
    several = {n for n in was if n.startswith(("scan_page2", "second page"))}
    assert not {n for n in was if (masters / n).read_bytes() != was[n]} - several, said
    # What it leaves out of a TIFF with several pages stands in the JXLs alone: no note, by which
    # a run that deletes would let them go.
    for t in tiffs.glob("*.tif"):
        with tifffile.TiffFile(t) as f:
            assert (b"jxlphoto-pixsum:" in f.pages[0].tags[700].value if 700 in f.pages[0].tags else False) == (len(f.pages) == 1), t.name
    was = {f.name: f.read_bytes() for f in masters.glob("*.jxl")}
    _run(REPO / "jxl_tiff_decoder.py", masters, tiffs, "--mode", "2", "--no-preview", "--provenance", "content",
         "--delete-source", "--delete-confirm-off", "--delete-skipped", code=1)
    assert several <= {f.name for f in masters.glob("*.jxl")}
    for n in was:
        (masters / n).write_bytes(was[n])
    f = tiffs / "prophoto.tif"
    with tifffile.TiffFile(f) as t:
        a, tags = t.pages[0].asarray(), t.pages[0].tags
        xmp, icc = tags[700].value, tags[34675].value
    assert b"jxlphoto-pixsum:1:" in xmp                 # an editor that keeps the note
    a[:40] = 65535 - a[:40]
    tifffile.imwrite(f, a, photometric="rgb", metadata=None, iccprofile=icc, extratags=[(700, 1, len(xmp), xmp, True)])
    os.utime(f, (now, now))
    _run(*sync)
    assert [n for n in was if (masters / n).read_bytes() != was[n]] == ["prophoto.jxl"]


def _some(lossless, tmp_path, *names):
    folder = tmp_path / "some"
    folder.mkdir()
    for n in names:
        shutil.copy(lossless / n, folder)
    return folder


SCAN = ["scan_page2.jxl", "scan_page2_page1_thumbnail.jxl", "scan_page2_page2.jxl"]


@needs_tools
def test_a_master_of_an_old_version_has_its_profile_in_creatortool(sources, lossless, tmp_path):
    folder = _some(lossless, tmp_path, "prophoto.jxl")
    jxl = folder / "prophoto.jxl"
    lines = json.loads(subprocess.run(["exiftool", "-j", "-XMP-dc:Relation", "prophoto.jxl"], cwd=folder, capture_output=True, check=True).stdout)[0]["Relation"]
    token = next(x for x in lines if x.startswith("jxlphoto-iccprofile:"))
    subprocess.run(["exiftool", "-q", "-overwrite_original", f"-XMP-dc:Relation-={token}",
                    f"-XMP-xmp:CreatorTool=Capture One | ICC:{token.partition(':')[2]}", jxl.name], cwd=folder, check=True)
    _run(SCRIPT, folder, tmp_path / "out")
    assert _pages(tmp_path / "out" / "prophoto.tif")[0][1][34675] == _pages(sources / "prophoto.tif")[0][1][34675]
    assert _said(tmp_path / "out" / "prophoto.tif")["XMP-xmp:CreatorTool"] == "Capture One"


@needs_tools
@pytest.mark.parametrize("gone", [0, 1, 2])
def test_a_missing_page_is_said_and_in_the_name(lossless, tmp_path, gone):
    folder = _some(lossless, tmp_path, *(n for i, n in enumerate(SCAN) if i != gone))
    said = _run(SCRIPT, folder, tmp_path / "out", code=1)
    assert "PAGES ARE MISSING" in said and "of 3" in said
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["scan_page2_INCOMPLETE.tif"]


@needs_tools
def test_pages_are_joined_inside_one_folder_only_and_never_twice(lossless, tmp_path):
    folder = _some(lossless, tmp_path, *SCAN)
    shutil.copytree(folder, folder / "again")
    _run(SCRIPT, folder, tmp_path / "out")
    assert [len(_pages(tmp_path / "out" / x / "scan_page2.tif")) for x in ("", "again")] == [3, 3]
    shutil.copy(folder / SCAN[1], folder / "a copy.jxl")
    assert "there twice" in _run(SCRIPT, folder, tmp_path / "out2", code=1)
    assert not (tmp_path / "out2" / "scan_page2.tif").exists() and (tmp_path / "out2" / "again" / "scan_page2.tif").exists()


@needs_tools
def test_a_changed_picture_gives_no_tiff(lossless, tmp_path):
    folder = _some(lossless, tmp_path, "grey.jxl", "no profile.jxl")
    data = bytearray((folder / "grey.jxl").read_bytes())
    data[-100] ^= 1
    (folder / "grey.jxl").write_bytes(data)
    assert "not the one its note names" in _run(SCRIPT, folder, tmp_path / "out", code=1)
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["no profile.tif"]


@needs_tools
def test_what_is_no_master_is_said(tmp_path):
    from PIL import Image
    folder = tmp_path / "in"
    folder.mkdir()
    Image.fromarray((_photo() // 257).astype("u1")).save(folder / "x.jpg")
    for name, whole in (("packed", 1), ("picture", 0)):
        subprocess.run(["cjxl", "x.jpg", f"{name}.jxl", f"--lossless_jpeg={whole}"], cwd=folder, capture_output=True, check=True)
    said = _run(SCRIPT, folder, tmp_path / "out")
    assert "packed.jxl: a packed JPEG" in said and "picture.jxl: has no note" in said and not (tmp_path / "out").exists()


@needs_tools
def test_it_writes_over_nothing(lossless, tmp_path):
    folder = _some(lossless, tmp_path, "grey.jxl")
    (folder / "grey.tif").write_text("mine")
    assert "not empty" in _run(SCRIPT, folder, folder, code=1)
    assert (folder / "grey.tif").read_text() == "mine"


@needs_tools
@pytest.mark.parametrize("program", ["djxl", "exiftool"])
def test_a_missing_program_is_one_clear_line(lossless, tmp_path, program):
    path = os.pathsep.join(p for p in os.environ["PATH"].split(os.pathsep) if p and not shutil.which(program, path=p))
    said = _run(SCRIPT, lossless, tmp_path / "out", code=1, PATH=path)
    assert said.startswith(f"The program {program} is missing. Get it from ") and len(said.splitlines()) == 1


# --- the page and the script --------------------------------------------------------------

def test_the_script_uses_nothing_of_the_toolkit():
    names = {n.module if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(ast.parse(SCRIPT.read_text("utf-8")))
             if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    assert {x for x in names if x not in sys.stdlib_module_names} == {"numpy", "tifffile"}


def test_the_page_names_every_note_the_script_reads():
    code, page = SCRIPT.read_text("utf-8"), PAGE.read_text("utf-8")
    notes = set(re.findall(r'notes(?:\.get\(|\[)"([a-z]+)"', code)) | set(re.findall(r'"([a-z]+)" (?:not )?in \w+(?:\.\w+)?\.notes', code))
    assert {"mpg", "page", "pages", "iccprofile", "depth", "subfiletype", "codesum"} <= notes
    assert not {n for n in notes if f"jxlphoto-{n}" not in page}
    assert "tools/get_tiffs_back.py" in page


def test_the_page_stays_short():
    text = re.sub(r"```.*?```", "", PAGE.read_text("utf-8"), flags=re.DOTALL)
    assert len(text.split()) <= 700
